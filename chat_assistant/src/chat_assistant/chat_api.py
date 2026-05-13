#!/usr/bin/env python3
"""
Chat Widget API — REST endpoint voor de website chat widget.
Draait op poort 8001. Embed de widget met:
  <script src="https://jouw-server.nl/widget.js"></script>
"""

import anthropic
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from chat_assistant.tools import (
    get_company_info,
    load_kb,
    search_knowledge_base,
)

app = FastAPI(title="Chat Assistant Widget API", docs_url=None, redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Tool definities voor de Anthropic API
TOOLS: list[dict] = [
    {
        "name": "search_knowledge_base",
        "description": "Zoek informatie op in de kennisbank van het bedrijf (producten, diensten, FAQ)",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Zoekvraag van de bezoeker"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_company_info",
        "description": "Haal naam, contactgegevens en openingstijden op van het bedrijf",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "escalate_to_human",
        "description": "Gebruik dit als de klant persoonlijke hulp nodig heeft of je het antwoord niet weet",
        "input_schema": {
            "type": "object",
            "properties": {
                "naam": {"type": "string", "description": "Naam van de klant"},
                "vraag": {"type": "string", "description": "De vraag of het probleem"},
                "email": {"type": "string", "description": "Email voor opvolging (optioneel)"},
            },
            "required": ["naam", "vraag"],
        },
    },
]


def run_tool(name: str, inputs: dict) -> str:
    if name == "search_knowledge_base":
        return search_knowledge_base(inputs["query"])
    if name == "get_company_info":
        return get_company_info()
    if name == "escalate_to_human":
        # TODO: stuur hier email/Slack notificatie naar het bedrijf
        naam = inputs.get("naam", "klant")
        email = inputs.get("email", "")
        return (
            f"Bedankt {naam}! Een medewerker neemt zo snel mogelijk contact op"
            f"{' via ' + email if email else ''}."
        )
    return "Onbekende tool"


class ChatRequest(BaseModel):
    message: str
    history: list[dict] = []


@app.post("/chat")
async def chat(req: ChatRequest) -> dict:
    kb = load_kb()
    company_name = kb.get("company_name", "het bedrijf")
    client = anthropic.AsyncAnthropic()

    messages = req.history + [{"role": "user", "content": req.message}]
    system = (
        f"Je bent een vriendelijke AI assistent voor {company_name}. "
        "Help bezoekers met vragen over producten, diensten en contact. "
        "Gebruik de beschikbare tools voor accurate informatie. "
        "Antwoord in de taal van de klant. Houd antwoorden beknopt en vriendelijk. "
        "Als je iets echt niet weet, gebruik de escalate_to_human tool."
    )

    while True:
        response = await client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            system=system,
            tools=TOOLS,
            messages=messages,
        )

        if response.stop_reason == "end_turn":
            text = "".join(b.text for b in response.content if hasattr(b, "text"))
            updated_history = messages + [{"role": "assistant", "content": text}]
            # Bewaar maximaal de laatste 10 berichten (geheugen beheren)
            return {"reply": text, "history": updated_history[-10:]}

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = run_tool(block.name, block.input)
                    tool_results.append(
                        {"type": "tool_result", "tool_use_id": block.id, "content": result}
                    )
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})
        else:
            raise HTTPException(status_code=500, detail="Onverwachte fout in Claude response")


@app.get("/widget.js")
async def widget_js() -> HTMLResponse:
    """Lever de embed-widget JavaScript. Voeg toe aan elke website met 1 regel HTML."""
    kb = load_kb()
    company = kb.get("company_name", "Chat")

    js = f"""
(function() {{
  const API = document.currentScript.src.replace('/widget.js', '');
  let history = [], open = false;

  const btn = Object.assign(document.createElement('button'), {{
    innerHTML: '💬',
  }});
  btn.style.cssText = 'position:fixed;bottom:24px;right:24px;width:56px;height:56px;border-radius:50%;background:#4F46E5;color:white;font-size:24px;border:none;cursor:pointer;box-shadow:0 4px 12px rgba(0,0,0,.2);z-index:9999;transition:.2s';

  const win = document.createElement('div');
  win.style.cssText = 'display:none;position:fixed;bottom:96px;right:24px;width:360px;height:520px;background:#fff;border-radius:16px;box-shadow:0 8px 32px rgba(0,0,0,.15);flex-direction:column;z-index:9999;font-family:-apple-system,sans-serif;overflow:hidden';
  win.innerHTML = `
    <div style="background:#4F46E5;color:#fff;padding:16px 20px;font-weight:600;font-size:15px;display:flex;justify-content:space-between;align-items:center">
      <span>💬 {company}</span>
      <span id="ac-close" style="cursor:pointer;font-size:18px;opacity:.8">✕</span>
    </div>
    <div id="ac-msgs" style="flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:10px"></div>
    <div style="padding:12px;border-top:1px solid #eee;display:flex;gap:8px">
      <input id="ac-in" type="text" placeholder="Stel een vraag..." style="flex:1;padding:10px 14px;border:1px solid #ddd;border-radius:24px;font-size:14px;outline:none">
      <button id="ac-send" style="background:#4F46E5;color:#fff;border:none;width:40px;height:40px;border-radius:50%;cursor:pointer;font-size:18px">→</button>
    </div>
  `;
  document.body.append(btn, win);

  function bubble(text, user) {{
    const el = document.createElement('div');
    el.style.cssText = `align-self:${{user?'flex-end':'flex-start'}};background:${{user?'#4F46E5':'#F3F4F6'}};color:${{user?'#fff':'#111'}};padding:10px 14px;border-radius:${{user?'16px 16px 4px 16px':'16px 16px 16px 4px'}};max-width:82%;font-size:14px;line-height:1.5;white-space:pre-wrap`;
    el.textContent = text;
    document.getElementById('ac-msgs').appendChild(el);
    el.scrollIntoView({{behavior:'smooth'}});
    return el;
  }}

  async function send() {{
    const inp = document.getElementById('ac-in');
    const msg = inp.value.trim();
    if (!msg) return;
    inp.value = '';
    bubble(msg, true);
    const typing = bubble('...', false);
    typing.style.opacity = '.5';
    try {{
      const r = await fetch(API + '/chat', {{
        method:'POST', headers:{{'Content-Type':'application/json'}},
        body: JSON.stringify({{message: msg, history}})
      }});
      const d = await r.json();
      typing.remove();
      bubble(d.reply, false);
      history = d.history;
    }} catch(e) {{
      typing.remove();
      bubble('Er ging iets mis. Probeer het opnieuw.', false);
    }}
  }}

  btn.onclick = () => {{
    open = !open;
    win.style.display = open ? 'flex' : 'none';
    if (open && !history.length) bubble('Hallo! Hoe kan ik u helpen? 😊', false);
  }};
  document.getElementById('ac-close').onclick = () => {{ open=false; win.style.display='none'; }};
  document.getElementById('ac-send').onclick = send;
  document.getElementById('ac-in').addEventListener('keydown', e => e.key==='Enter' && send());
}})();
"""
    return HTMLResponse(content=js, media_type="application/javascript")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001, reload=True)
