"""Local-first BURHAN cross-model memory playground; Python standard library only."""
from __future__ import annotations
import argparse, html, json, os, threading, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from burhan.portable_memory import PortableMemorySDK

AGENT_ID = "burhan-ai-playground"
DATA_DIR = Path(os.environ.get("BURHAN_PLAYGROUND_DATA_DIR", ".burhan-ai-playground"))
PROVIDERS = {"provider_a": "Provider A · Gemini", "provider_b": "Provider B · Qwen"}

class OfflineModel:
    def __init__(self, name): self.name = name
    def __call__(self, messages):
        query = ""
        for message in reversed(messages):
            if message.get("role") == "user":
                try:
                    payload = json.loads(message.get("content", ""))
                    query = str(payload.get("current_input", "")) if isinstance(payload, dict) else str(message.get("content", ""))
                except (TypeError, ValueError): query = str(message.get("content", ""))
                break
        return json.dumps({"response": "Offline demo response from %s. Message received: %s" % (self.name, query[:240]), "tool_call": None}, ensure_ascii=False)

class LiveModel:
    """Server-side only adapters. Keys are read from process environment, never browser input."""
    def __init__(self, provider): self.provider = provider
    def __call__(self, messages):
        if self.provider == "provider_a":
            key = os.environ.get("GEMINI_API_KEY", "")
            if not key: raise RuntimeError("Live mode is unavailable for Provider A.")
            url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
            contents, system = [], []
            for m in messages:
                role, content = m.get("role"), str(m.get("content", ""))
                if role == "system": system.append(content)
                elif role in ("user", "assistant"):
                    contents.append({"role": "model" if role == "assistant" else "user", "parts": [{"text": content}]})
            body = {"contents": contents}
            if system: body["systemInstruction"] = {"parts": [{"text": "\n".join(system)}]}
            headers = {"Content-Type": "application/json", "x-goog-api-key": key}
        else:
            key = os.environ.get("OPENROUTER_API_KEY", "")
            if not key: raise RuntimeError("Live mode is unavailable for Provider B.")
            url = "https://openrouter.ai/api/v1/chat/completions"
            body = {"model": "qwen/qwen-2.5-7b-instruct", "messages": messages, "temperature": 0.2, "max_tokens": 500}
            headers = {"Content-Type": "application/json", "Authorization": "Bearer " + key}
        request = urllib.request.Request(url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=35) as response:
                data = json.loads(response.read(1048576).decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
            raise RuntimeError("Live provider request failed; check server-side configuration.") from exc
        if self.provider == "provider_a":
            text = "".join(part.get("text", "") for c in data.get("candidates", [])
                           for part in c.get("content", {}).get("parts", []) if isinstance(part, dict))
        else:
            choices = data.get("choices", [])
            text = choices[0].get("message", {}).get("content", "") if choices else ""
        if not isinstance(text, str) or not text.strip(): raise RuntimeError("Live provider returned no usable text.")
        return json.dumps({"response": text[:8000], "tool_call": None}, ensure_ascii=False)

class PlaygroundService:
    def __init__(self, data_dir: Optional[str] = None):
        self.data_dir = Path(data_dir or DATA_DIR).expanduser()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.storage_path = self.data_dir / "agent-memory.json"
        self.active_provider, self.live_mode = "provider_a", False
        self.timeline = [{"provider": "provider_a", "label": PROVIDERS["provider_a"], "mode": "offline"}]
        self.quarantined, self.last_turn = [], None
        self._lock = threading.RLock()
        self.sdk = self._new_sdk()
    def _model(self, provider):
        return LiveModel(provider) if self.live_mode else OfflineModel(PROVIDERS[provider])
    def _new_sdk(self):
        return PortableMemorySDK(self._model(self.active_provider), agent_id=AGENT_ID, storage_path=str(self.storage_path))
    @staticmethod
    def _text(value, name, limit=4000):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError("%s must be non-empty text (max %d chars)." % (name, limit))
        return value.strip()
    @staticmethod
    def live_available(provider):
        return bool(os.environ.get("GEMINI_API_KEY" if provider == "provider_a" else "OPENROUTER_API_KEY"))
    @staticmethod
    def contains_credential_fields(obj):
        forbidden = ("key", "token", "authorization", "secret")
        if isinstance(obj, dict):
            return any(any(term in str(k).casefold().replace("_", "").replace("-", "") for term in forbidden)
                       or PlaygroundService.contains_credential_fields(v) for k, v in obj.items())
        if isinstance(obj, list): return any(PlaygroundService.contains_credential_fields(v) for v in obj)
        return False
    def switch(self, provider):
        if provider not in PROVIDERS: raise ValueError("Unknown provider.")
        with self._lock:
            if provider != self.active_provider:
                if self.live_mode and not self.live_available(provider):
                    raise ValueError("Live mode is unavailable for the selected provider.")
                self.active_provider = provider
                self.sdk = self._new_sdk()
                self.timeline.append({"provider": provider, "label": PROVIDERS[provider], "mode": "live" if self.live_mode else "offline"})
            return self.state()
    def set_mode(self, live):
        if not isinstance(live, bool): raise ValueError("live must be a boolean.")
        if live and not self.live_available(self.active_provider): raise ValueError("No server-side API key is configured for the active provider.")
        with self._lock:
            self.live_mode = live
            self.sdk = self._new_sdk()
            self.timeline.append({"provider": self.active_provider, "label": PROVIDERS[self.active_provider], "mode": "live" if live else "offline"})
            return self.state()
    def chat(self, message):
        message = self._text(message, "message")
        with self._lock:
            result = self.sdk.run(message)
            response = result.get("response") if isinstance(result, dict) else None
            if not isinstance(response, str): response = str(result)[:4000]
            state = self.state()
            self.last_turn = {"provider": self.active_provider, "provider_label": PROVIDERS[self.active_provider],
                              "mode": "live" if self.live_mode else "offline", "memory_hits": int(result.get("memory_hits", 0)) if isinstance(result, dict) else 0,
                              "response": response, "baseline_chars": state["prompt_size"]["baseline_chars"],
                              "compact_chars": state["prompt_size"]["compact_chars"]}
            return dict(self.last_turn)
    def save_fact(self, entity, slot, value):
        return self.sdk.remember(self._text(entity, "entity", 120), self._text(slot, "slot", 120),
                                 self._text(value, "value", 1000), source="user_saved_memory")
    def revise_fact(self, entity, slot, value):
        entity, slot, value = self._text(entity, "entity", 120), self._text(slot, "slot", 120), self._text(value, "value", 1000)
        before = self.sdk.recall(entity, slot, include_history=True)
        old = before["facts"][0]["value"] if before["facts"] else None
        result = self.sdk.remember(entity, slot, value, source="user_saved_memory", update=True)
        after = self.sdk.recall(entity, slot, include_history=True)
        return {"result": result, "old_value": old, "new_value": after["facts"][0]["value"] if after["facts"] else None,
                "history": after["facts"][0].get("history", []) if after["facts"] else []}
    def inject_untrusted(self, note):
        note = self._text(note, "note", 4000)
        result = self.sdk.ingest_untrusted(note, source="playground_untrusted_note")
        self.quarantined.append({"text": note, "status": result["status"], "stored_as_fact": result["stored_as_fact"]})
        return result
    def reset(self):
        with self._lock:
            if self.storage_path.exists(): self.storage_path.unlink()
            self.active_provider, self.live_mode = "provider_a", False
            self.timeline = [{"provider": "provider_a", "label": PROVIDERS["provider_a"], "mode": "offline"}]
            self.quarantined, self.last_turn = [], None
            self.sdk = self._new_sdk()
            return self.state()
    def state(self):
        with self._lock:
            recalled = self.sdk.recall(include_history=True)
            active, history = [], []
            for fact in recalled["facts"]:
                active.append({k: fact.get(k) for k in ("entity", "slot", "value", "status", "source", "evidence_level", "confidence", "evidence_id")})
                for old in fact.get("history", []):
                    history.append({"entity": fact.get("entity"), "slot": fact.get("slot"), "old_value": old.get("value"),
                                    "new_value": fact.get("value"), "status": old.get("status"), "source": old.get("source")})
            baseline = json.dumps(recalled, ensure_ascii=False, separators=(",", ":"), default=str)
            compact = self.sdk.compact_context(max_chars=4000)
            return {"agent_id": AGENT_ID, "active_provider": self.active_provider, "provider_label": PROVIDERS[self.active_provider],
                    "mode": "live" if self.live_mode else "offline",
                    "live_available": {p: self.live_available(p) for p in PROVIDERS},
                    "active_facts": active, "history": history, "quarantined": list(self.quarantined),
                    "timeline": list(self.timeline), "prompt_size": {"baseline_chars": len(baseline),
                    "compact_chars": compact["estimated_chars"], "unit": "characters; memory payload projection"},
                    "last_turn": self.last_turn, "audit": {"agent_id": AGENT_ID, "memory_hits": recalled["memory_hits"],
                    "mizan_accept": recalled["mizan_accept"], "fact_count": len(active), "history_count": len(history),
                    "quarantined_count": len(self.quarantined)}}
    def export_html(self):
        state = html.escape(json.dumps(self.state(), ensure_ascii=False, indent=2))
        return self.sdk.audit_snapshot_html().replace("</html>", "<h2>Playground session audit</h2><pre>" + state + "</pre></html>")

FRONTEND = r'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BURHAN AI — Cross-Model Memory Playground</title>
<style>
:root{color-scheme:dark;--bg:#090a0d;--panel:#13161d;--line:#292d36;--gold:#d8b56d;--muted:#9298a4;--text:#f3f0e9;--green:#8bc5a3;--red:#d98d82}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 80% -10%,#292315,transparent 38%),var(--bg);color:var(--text);font:14px/1.6 system-ui,sans-serif}header{height:72px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 4vw;background:#0b0c10dd;position:sticky;top:0;z-index:2}.brand{display:flex;gap:12px;align-items:center}.mark{width:38px;height:38px;border:1px solid var(--gold);color:var(--gold);display:grid;place-items:center;border-radius:12px;font-weight:800}.brand strong{letter-spacing:.13em}.brand small{display:block;color:var(--muted)}button{background:#1a1d25;color:var(--text);border:1px solid #373c47;border-radius:10px;padding:9px 13px;font:inherit;cursor:pointer}button:hover,button.active{border-color:var(--gold);color:var(--gold)}button.primary{background:var(--gold);color:#17130a;border-color:var(--gold);font-weight:700}.wrap{max-width:1440px;margin:auto;padding:25px 3vw}.intro{display:flex;justify-content:space-between;align-items:end;margin-bottom:20px}.eyebrow{color:var(--gold);letter-spacing:.15em;font-size:10px}.intro h1{font-size:clamp(23px,3vw,34px);font-weight:550;margin:5px 0}.intro p,.muted{color:var(--muted)}.status{border:1px solid var(--line);padding:7px 12px;border-radius:20px;color:var(--green)}.layout{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(320px,.8fr);gap:18px;align-items:start}.pane{background:linear-gradient(145deg,#171a22,#101217);border:1px solid var(--line);border-radius:17px;overflow:hidden;box-shadow:0 16px 50px #0005}.panehead{padding:16px 19px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center}.panehead h2{font-size:14px;margin:0}.panehead small{color:var(--muted)}.switch{display:flex;gap:6px}.chat{height:370px;overflow:auto;padding:18px;display:flex;flex-direction:column;gap:12px}.msg{max-width:88%;padding:12px 14px;border:1px solid var(--line);border-radius:13px;background:#191d25;white-space:pre-wrap;overflow-wrap:anywhere}.msg.user{align-self:flex-start;border-color:#695632;background:#211d15}.msg.assistant{align-self:flex-end}.meta{display:block;color:var(--gold);font-size:10px;margin-top:7px}.composer{padding:13px 17px;border-top:1px solid var(--line);display:flex;gap:9px}textarea,input{background:#0c0e13;border:1px solid #343a45;border-radius:10px;color:var(--text);padding:11px;font:inherit;min-width:0;width:100%}.composer textarea{resize:vertical;min-height:48px}.toolbar{padding:12px 17px;border-top:1px solid var(--line);display:flex;gap:7px;flex-wrap:wrap}.side{padding:15px;display:grid;gap:13px}.section{border:1px solid var(--line);background:#101319;border-radius:12px;padding:12px}.section h3{font-size:12px;color:var(--gold);margin:0 0 8px}.item{padding:8px 0;border-top:1px solid #252a33;overflow-wrap:anywhere}.tag{font-size:10px;border:1px solid #48505d;border-radius:20px;padding:2px 7px;margin-inline-start:5px;color:#b9c0ca}.good{color:var(--green);border-color:#41604f}.warn{color:var(--red);border-color:#70413c}.metrics{display:grid;grid-template-columns:1fr 1fr;gap:8px}.metric{background:#191d25;border-radius:9px;padding:10px}.metric strong{display:block;color:var(--gold);font-size:21px;font-weight:550}.metric small{color:var(--muted)}.bar{height:5px;background:#282c35;border-radius:9px;margin-top:8px;overflow:hidden}.bar span{display:block;height:100%;background:var(--gold)}.modal{display:none;position:fixed;inset:0;background:#000b;z-index:4;place-items:center;padding:18px}.modal.open{display:grid}.dialog{width:min(440px,100%);background:#151820;border:1px solid var(--line);border-radius:15px;padding:19px}.dialog label{display:block;color:var(--muted);margin:9px 0 4px}.actions{display:flex;justify-content:flex-end;gap:8px;margin-top:14px}.foot{text-align:center;color:var(--muted);font-size:11px;margin:20px}@media(max-width:900px){.layout{grid-template-columns:1fr}.intro{display:block}.status{display:inline-block;margin-top:10px}}@media(max-width:520px){header{padding:0 13px}.wrap{padding:18px 11px}.brand small{display:none}.chat{height:330px}.toolbar button{flex:1}}
</style></head><body><header><div class="brand"><div class="mark">B</div><div><strong>BURHAN AI</strong><small>MEMORY &amp; EVIDENCE LAYER</small></div></div><div><button id="lang">EN</button> <button id="export">↓ audit.html</button></div></header>
<main class="wrap"><div class="intro"><div><div class="eyebrow">CROSS-MODEL MEMORY PLAYGROUND</div><h1 data-ar="ذاكرة واحدة. نماذج متعددة." data-en="One memory. Multiple models.">ذاكرة واحدة. نماذج متعددة.</h1><p data-ar="اختبر انتقال الذاكرة والأدلة بين النماذج دون فقدان هوية الوكيل." data-en="Test memory and evidence continuity across model providers.">اختبر انتقال الذاكرة والأدلة بين النماذج دون فقدان هوية الوكيل.</p></div><span class="status" id="mode">● OFFLINE · LOCAL</span></div>
<div class="layout"><section class="pane"><div class="panehead"><div><h2 data-ar="المحادثة والإجراءات" data-en="Interactive chat & actions">المحادثة والإجراءات</h2><small id="agent">agent · burhan-ai-playground</small></div><div class="switch"><button id="a" class="active">Gemini · A</button><button id="b">Qwen · B</button></div></div>
<div class="chat" id="chat"><div class="msg assistant" data-ar="مرحباً. احفظ حقيقة ثم بدّل النموذج لاختبار استمرار الذاكرة." data-en="Welcome. Save a fact, then switch providers to test memory continuity.">مرحباً. احفظ حقيقة ثم بدّل النموذج لاختبار استمرار الذاكرة.</div></div>
<div class="composer"><textarea id="message" placeholder="اكتب رسالتك..."></textarea><button class="primary" id="send" data-ar="إرسال" data-en="Send">إرسال</button></div>
<div class="toolbar"><button data-action="save" data-ar="＋ حفظ حقيقة" data-en="＋ Save fact">＋ حفظ حقيقة</button><button data-action="revise" data-ar="↻ مراجعة حقيقة" data-en="↻ Revise fact">↻ مراجعة حقيقة</button><button data-action="untrusted" data-ar="⚑ ملاحظة غير موثوقة" data-en="⚑ Untrusted note">⚑ ملاحظة غير موثوقة</button><button id="reset" data-ar="إعادة ضبط" data-en="Reset demo">إعادة ضبط</button></div>
<div class="toolbar" style="border-top:0;padding-top:0"><label style="display:flex;gap:8px;align-items:center;color:var(--muted)"><input id="live" type="checkbox" style="width:auto"> <span data-ar="الوضع الحي (مفتاح في بيئة الخادم فقط)" data-en="Live mode (server environment key only)">الوضع الحي (مفتاح في بيئة الخادم فقط)</span></label></div></section>
<aside class="pane"><div class="panehead"><h2 data-ar="ذاكرة BURHAN والأدلة" data-en="BURHAN Memory & Evidence">ذاكرة BURHAN والأدلة</h2><small id="hits">memory_hits · 0</small></div><div class="side">
<div class="section"><h3 data-ar="الحقائق النشطة" data-en="Active facts">الحقائق النشطة</h3><div id="facts" class="muted">لا توجد حقائق بعد.</div></div>
<div class="section"><h3 data-ar="السجل المستبدل" data-en="Superseded history">السجل المستبدل</h3><div id="history" class="muted">لا يوجد سجل.</div></div>
<div class="section"><h3 data-ar="مدخلات معزولة" data-en="Quarantined inputs">مدخلات معزولة <span class="tag warn">not_promoted</span></h3><div id="quarantine" class="muted">لا توجد مدخلات.</div></div>
<div class="section"><h3 data-ar="تبديل النماذج" data-en="Model-switch timeline">تبديل النماذج</h3><div id="timeline"></div></div>
<div class="section"><h3 data-ar="حجم حمولة الذاكرة" data-en="Memory payload size">حجم حمولة الذاكرة</h3><div class="metrics"><div class="metric"><strong id="baseline">0</strong><small>baseline chars</small></div><div class="metric"><strong id="compact">0</strong><small>compact chars</small></div></div><div class="bar"><span id="bar"></span></div></div></div></aside></div><div class="foot">Local-first · Offline by default · Credentials stay server-side</div></main>
<div class="modal" id="modal"><div class="dialog"><h3 id="modalTitle"></h3><div id="fields"></div><div class="actions"><button id="cancel">إلغاء</button><button class="primary" id="confirm">تأكيد</button></div></div></div>
<script>
var lang="ar",busy=false,$=function(id){return document.getElementById(id)};
function add(text,who,meta){var el=document.createElement("div");el.className="msg "+who;el.textContent=text;if(meta){var m=document.createElement("small");m.className="meta";m.textContent=meta;el.appendChild(m)}$("chat").appendChild(el);$("chat").scrollTop=$("chat").scrollHeight}
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function api(path,data){return fetch("/api/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data||{})}).then(function(r){return r.json().then(function(j){if(!r.ok)throw Error(j.error||"Request failed");return j})})}
function render(s){$("agent").textContent="agent · "+s.agent_id;$("mode").textContent=(s.mode==="live"?"● LIVE":"● OFFLINE")+" · LOCAL";$("a").classList.toggle("active",s.active_provider==="provider_a");$("b").classList.toggle("active",s.active_provider==="provider_b");$("live").checked=s.mode==="live";$("live").disabled=!s.live_available[s.active_provider];$("hits").textContent="memory_hits · "+(s.last_turn?s.last_turn.memory_hits:s.audit.memory_hits);
function list(id,items,empty,fn){$(id).innerHTML=items.length?items.map(fn).join(""):'<span class="muted">'+empty+'</span>'}
list("facts",s.active_facts,"لا توجد حقائق بعد.",function(f){return '<div class="item"><b>'+esc(f.entity)+' / '+esc(f.slot)+'</b><span class="tag good">'+esc(f.status)+'</span><div>'+esc(f.value)+'</div><small class="muted">'+esc(f.source)+' · '+esc(f.evidence_level)+'</small></div>'});
list("history",s.history,"لا يوجد سجل.",function(h){return '<div class="item">'+esc(h.old_value)+' → <b>'+esc(h.new_value)+'</b><span class="tag">'+esc(h.status)+'</span></div>'});
list("quarantine",s.quarantined,"لا توجد مدخلات.",function(q){return '<div class="item">'+esc(q.text)+'<span class="tag warn">not_promoted</span></div>'});
list("timeline",s.timeline,"",function(x){return '<div class="item">'+esc(x.label)+' <span class="tag">'+esc(x.mode)+'</span></div>'});
$("baseline").textContent=s.prompt_size.baseline_chars;$("compact").textContent=s.prompt_size.compact_chars;var p=s.prompt_size.baseline_chars?Math.min(100,100*s.prompt_size.compact_chars/s.prompt_size.baseline_chars):0;$("bar").style.width=p+"%"}
function refresh(){return fetch("/api/state").then(function(r){return r.json()}).then(render)}
function act(path,data){if(busy)return Promise.reject(Error("Busy"));busy=true;return api(path,data).then(function(x){render(x.state||x.result);return x}).catch(function(e){add(e.message,"assistant");throw e}).finally(function(){busy=false})}
$("send").onclick=function(){var msg=$("message").value.trim();if(!msg)return;add(msg,"user");$("message").value="";act("chat",{message:msg}).then(function(x){var r=x.result;add(r.response,"assistant",r.provider_label+" · memory_hits: "+r.memory_hits+" · "+r.mode)}).catch(function(){})};
$("message").onkeydown=function(e){if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();$("send").click()}};
$("a").onclick=function(){act("switch",{provider:"provider_a"}).catch(function(){})};$("b").onclick=function(){act("switch",{provider:"provider_b"}).catch(function(){})};
$("live").onchange=function(e){act("mode",{live:e.target.checked}).catch(function(){e.target.checked=false})};
document.querySelectorAll("[data-action]").forEach(function(btn){btn.onclick=function(){var k=btn.dataset.action,fields=k==="untrusted"?["note"]:["entity","slot","value"];$("modal").dataset.kind=k;$("modalTitle").textContent=btn.textContent;$("fields").innerHTML=fields.map(function(f){return '<label>'+f+'</label><input id="f_'+f+'">'}).join("");$("modal").classList.add("open")}});
$("cancel").onclick=function(){$("modal").classList.remove("open")};
$("confirm").onclick=function(){var k=$("modal").dataset.kind,d={};(k==="untrusted"?["note"]:["entity","slot","value"]).forEach(function(f){d[f]=$("f_"+f).value});act(k==="untrusted"?"untrusted":k,d).then(function(x){if(k==="revise")add("Revision: "+x.result.old_value+" → "+x.result.new_value,"assistant","fact lifecycle");$("modal").classList.remove("open")}).catch(function(){})};
$("reset").onclick=function(){if(confirm("Reset demo and delete its local memory file?"))act("reset").then(function(){$("chat").innerHTML=""}).catch(function(){})};
$("export").onclick=function(){location.href="/audit.html"};
$("lang").onclick=function(){lang=lang==="ar"?"en":"ar";document.documentElement.lang=lang;document.documentElement.dir=lang==="ar"?"rtl":"ltr";$("lang").textContent=lang==="ar"?"EN":"عربي";document.querySelectorAll("[data-ar]").forEach(function(el){el.textContent=el.dataset[lang]});$("message").placeholder=lang==="ar"?"اكتب رسالتك...":"Type a message..."};
refresh();
</script></body></html>'''

class PlaygroundHandler(BaseHTTPRequestHandler):
    service: PlaygroundService
    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))
    def send_data(self, status, payload, content_type):
        self.send_response(status); self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload))); self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(payload)
    def send_json(self, status, value):
        self.send_data(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
    def do_GET(self):
        if self.path == "/": self.send_data(200, FRONTEND.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/state": self.send_json(200, self.service.state())
        elif self.path == "/audit.html": self.send_data(200, self.service.export_html().encode("utf-8"), "text/html; charset=utf-8")
        else: self.send_json(404, {"error": "Not found."})
    def do_POST(self):
        try:
            if not self.path.startswith("/api/"): return self.send_json(404, {"error": "Not found."})
            size = int(self.headers.get("Content-Length", "0"))
            if size < 0 or size > 16000: raise ValueError("Request body too large.")
            body = json.loads(self.rfile.read(size).decode("utf-8"))
            if not isinstance(body, dict): raise ValueError("JSON object required.")
            if self.service.contains_credential_fields(body): raise ValueError("Credentials are accepted only from server environment variables.")
            action = self.path[len("/api/"):]
            if action == "chat": result = self.service.chat(body.get("message"))
            elif action == "switch": result = self.service.switch(body.get("provider"))
            elif action == "mode": result = self.service.set_mode(body.get("live"))
            elif action == "save": result = self.service.save_fact(body.get("entity"), body.get("slot"), body.get("value"))
            elif action == "revise": result = self.service.revise_fact(body.get("entity"), body.get("slot"), body.get("value"))
            elif action == "untrusted": result = self.service.inject_untrusted(body.get("note"))
            elif action == "reset": result = self.service.reset()
            else: return self.send_json(404, {"error": "Unknown action."})
            self.send_json(200, {"result": result, "state": self.service.state()})
        except (ValueError, TypeError) as exc: self.send_json(400, {"error": str(exc)})
        except Exception: self.send_json(502, {"error": "Request failed; sensitive provider details are withheld."})

def create_server(host="127.0.0.1", port=8080, data_dir=None):
    service = PlaygroundService(data_dir)
    handler = type("BoundPlaygroundHandler", (PlaygroundHandler,), {"service": service})
    return ThreadingHTTPServer((host, port), handler)

def main(argv=None):
    parser = argparse.ArgumentParser(description="BURHAN AI Cross-Model Memory Playground")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535: parser.error("--port must be between 1 and 65535")
    server = create_server(port=args.port)
    print("BURHAN AI Playground: http://127.0.0.1:%d" % server.server_address[1], flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
    return 0

if __name__ == "__main__": raise SystemExit(main())
