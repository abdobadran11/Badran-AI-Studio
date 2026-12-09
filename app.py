import os
import re
import time
import uuid
import base64
import urllib.parse
import requests
import gradio as gr
from PIL import Image
from gtts import gTTS
from ddgs import DDGS

OLLAMA_BASE = "http://localhost:11434"
OLLAMA_URL = f"{OLLAMA_BASE}/api/chat"
DEFAULT_MODEL = "qwen2.5:3b"

os.makedirs("generated_images", exist_ok=True)
os.makedirs("tts_audio", exist_ok=True)

SYSTEM_PROMPT = """أنت منظومة ذكاء اصطناعي متطورة (Badran AI) قام بتصميمها وبرمجتها وتطويرها المطور "عبده بدران" (Abdo Badran).
إذا سألك أحد من صنعك أو من مطورك، أجب بفخر ووضوح أن المطور عبده بدران هو من قام ببنائك وتطويرك.
تتحدث باللغة العربية الفصحى الحديثة أو اللهجة المصرية المهذبة، وتقدم إجابات دقيقة ومنظمة في البرمجة، تحليل الملفات، البحث، والإبداع."""


def get_models():
    try:
        r = requests.get(f"{OLLAMA_BASE}/api/tags", timeout=3)
        if r.status_code == 200:
            return [m["name"] for m in r.json().get("models", [])]
    except Exception:
        pass
    return []


def get_active_text_model():
    models = get_models()
    if DEFAULT_MODEL in models:
        return DEFAULT_MODEL
    for m in models:
        if "qwen" in m or "llama" in m or "gemma" in m:
            return m
    return models[0] if models else DEFAULT_MODEL


def get_vision_model():
    models = get_models()
    for m in models:
        if any(k in m.lower() for k in ["moondream", "llava", "vision", "minicpm"]):
            return m
    return None


def search_internet(query: str) -> str:
    try:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, region="eg-ar", max_results=5):
                results.append(f"• {r.get('title', '')}: {r.get('body', '')}")
        return "\n".join(results) if results else "لم يتم العثور على نتائج مطابقة."
    except Exception as e:
        return f"تعذر البحث حالياً ({str(e)})."


def read_uploaded_file(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()
    filename = os.path.basename(file_path)
    try:
        if ext in [".txt", ".py", ".js", ".html", ".css", ".json", ".md", ".csv", ".sh", ".log"]:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read(12000)
            return f"📄 محتوى الملف ({filename}):\n```\n{content}\n```"
        elif ext == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(file_path)
            pages_text = []
            for i, page in enumerate(reader.pages[:10]):
                pages_text.append(page.extract_text() or "")
            full_text = "\n".join(pages_text)[:12000]
            return f"📕 نص مستخرج من ملف PDF ({filename}):\n{full_text}"
        elif ext in [".xlsx", ".xls"]:
            import pandas as pd
            df = pd.read_excel(file_path)
            return f"📊 بيانات ملف Excel ({filename}) - أول 30 صف:\n{df.head(30).to_string()}"
        else:
            return f"📎 تم إرفاق الملف: {filename} (صيغة {ext})."
    except Exception as e:
        return f"⚠️ تعذر قراءة الملف {filename}: {str(e)}"


def translate_prompt_to_english(arabic_prompt: str) -> str:
    model = get_active_text_model()
    try:
        res = requests.post(
            OLLAMA_URL,
            json={
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": "Translate the user's image description into a concise, detailed English image generation prompt. Output ONLY the English prompt without quotes or explanations.",
                    },
                    {"role": "user", "content": arabic_prompt},
                ],
                "stream": False,
            },
            timeout=25,
        )
        if res.status_code == 200:
            en = res.json().get("message", {}).get("content", "").strip()
            if en:
                return en
    except Exception:
        pass
    return arabic_prompt


def generate_ai_image(prompt_text: str):
    en_prompt = translate_prompt_to_english(prompt_text)
    encoded = urllib.parse.quote(f"{en_prompt}, ultra detailed, high quality, 8k")
    seed = int(time.time()) % 100000
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&seed={seed}&nologo=true"
    try:
        resp = requests.get(url, timeout=45)
        if resp.status_code == 200 and resp.content:
            img_path = os.path.join("generated_images", f"badran_ai_{uuid.uuid4().hex[:8]}.jpg")
            with open(img_path, "wb") as f:
                f.write(resp.content)
            return img_path, en_prompt
    except Exception:
        pass
    return None, en_prompt


def text_to_speech_file(text: str):
    clean = re.sub(r"[*#`>_\[\]()]", "", text)
    clean = re.sub(r"http\S+", "", clean).strip()
    if not clean:
        return None
    clean = clean[:600]
    try:
        lang = "ar" if re.search(r"[\u0600-\u06FF]", clean) else "en"
        audio_path = os.path.join("tts_audio", f"voice_{uuid.uuid4().hex[:8]}.mp3")
        tts = gTTS(text=clean, lang=lang)
        tts.save(audio_path)
        return audio_path
    except Exception:
        return None


def extract_text_from_history_item(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for p in content:
            if isinstance(p, dict) and "text" in p:
                parts.append(p["text"])
            elif isinstance(p, str):
                parts.append(p)
        return " ".join(parts)
    return ""


def process_chat(user_msg_dict, history, voice_enabled):
    history = history or []
    if not user_msg_dict:
        yield history, None
        return

    text = (user_msg_dict.get("text") or "").strip()
    files = user_msg_dict.get("files") or []

    if not text and not files:
        yield history, None
        return

    # عرض رسالة المستخدم والملفات المرفقة في المحادثة
    for f_path in files:
        history.append({"role": "user", "content": {"path": f_path}})
    if text:
        history.append({"role": "user", "content": text})

    history.append({"role": "assistant", "content": "⏳ جاري المعالجة..."})
    yield history, None

    # 1. التحقق من طلب إنشاء صورة
    img_triggers = ("ارسم ", "ارسملي ", "صمم صورة ", "انشئ صورة ", "ولد صورة ", "تخيل ")
    if text.startswith(img_triggers) and not files:
        clean_desc = text
        for trig in img_triggers:
            if clean_desc.startswith(trig):
                clean_desc = clean_desc[len(trig):].strip()
                break
        history[-1]["content"] = "🎨 جاري تصميم وتوليد الصورة بدقة عالية..."
        yield history, None
        img_path, en_prompt = generate_ai_image(clean_desc)
        if img_path and os.path.exists(img_path):
            history[-1]["content"] = f"✨ تم إنشاء الصورة بنجاح بواسطة **Badran AI**\n*(الوصف: {en_prompt})*"
            history.append({"role": "assistant", "content": {"path": img_path}})
            audio_out = text_to_speech_file("تم تصميم الصورة بنجاح") if voice_enabled else None
            yield history, audio_out
            return
        else:
            history[-1]["content"] = "⚠️ تعذر الاتصال بخدمة توليد الصور حالياً، تأكد من اتصال الإنترنت."
            yield history, None
            return

    # 2. معالجة الملفات والصور المرفقة
    attached_texts = []
    attached_images_b64 = []
    image_info_notes = []

    for f_path in files:
        ext = os.path.splitext(f_path)[1].lower()
        if ext in [".png", ".jpg", ".jpeg", ".webp", ".bmp"]:
            try:
                with Image.open(f_path) as im:
                    w, h = im.size
                    mode = im.mode
                    image_info_notes.append(f"صورة مرفقة ({os.path.basename(f_path)} - الأبعاد {w}x{h} بكسل، نظام الألوان {mode})")
                with open(f_path, "rb") as img_f:
                    attached_images_b64.append(base64.b64encode(img_f.read()).decode("utf-8"))
            except Exception as e:
                image_info_notes.append(f"تعذر قراءة الصورة: {e}")
        else:
            attached_texts.append(read_uploaded_file(f_path))

    # 3. تجهيز الطلب للنموذج اللغوي
    final_prompt = text
    if text.startswith("ابحث عن ") or text.startswith("بحث "):
        q = text.replace("ابحث عن ", "", 1).replace("بحث ", "", 1)
        web_res = search_internet(q)
        final_prompt = f"لخّص نتائج البحث التالية بشكل احترافي ومنظم:\n\n{web_res}"

    if attached_texts:
        docs_block = "\n\n".join(attached_texts)
        user_q = final_prompt if final_prompt else "قم بتحليل وتلخيص هذه الملفات المرفقة بالتفصيل."
        final_prompt = f"{docs_block}\n\nالمطلوب من المستخدم: {user_q}"

    # اختيار النموذج المناسب (رؤية بصرية إذا وجدت صورة ونموذج رؤية)
    vision_model = get_vision_model() if attached_images_b64 else None
    active_model = vision_model if vision_model else get_active_text_model()

    if attached_images_b64 and not vision_model:
        notes = " | ".join(image_info_notes)
        user_q = final_prompt if final_prompt else "صف هذه الصورة"
        final_prompt = (
            f"[ملاحظة تقنية: المستخدم أرفق {notes}. النموذج الحالي نصي فقط، "
            f"اشرح له بلطف ما يمكنك مساعدته به بخصوص الصورة، وأخبره أنه لتفعيل التحليل البصري الكامل للصور محلياً يمكنه تشغيل الأمر: ollama pull moondream]\n"
            f"رسالة المستخدم: {user_q}"
        )

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in history[:-2][-6:]:
        role = item.get("role")
        c = extract_text_from_history_item(item.get("content"))
        if role in ["user", "assistant"] and c and not c.startswith("⏳"):
            messages.append({"role": role, "content": c})

    user_payload = {"role": "user", "content": final_prompt or "مرحباً"}
    if vision_model and attached_images_b64:
        user_payload["images"] = attached_images_b64
    messages.append(user_payload)

    # 4. البث المباشر للرد من المحرك المحلي
    try:
        import json as _json
        resp = requests.post(
            OLLAMA_URL,
            json={"model": active_model, "messages": messages, "stream": True},
            stream=True,
            timeout=90,
        )
        if resp.status_code == 200:
            full_reply = ""
            for line in resp.iter_lines():
                if line:
                    chunk = _json.loads(line.decode("utf-8"))
                    full_reply += chunk.get("message", {}).get("content", "")
                    history[-1]["content"] = full_reply
                    yield history, None
            audio_out = text_to_speech_file(full_reply) if voice_enabled else None
            yield history, audio_out
            return
        history[-1]["content"] = f"⚠️ تنبيه من المحرك ({resp.status_code}): {resp.text}"
        yield history, None
    except requests.exceptions.ConnectionError:
        history[-1]["content"] = "⚠️ المحرك المحلي Ollama غير متصل. شغّله في الـ Terminal بالأمر: `ollama serve`"
        yield history, None
    except Exception as e:
        history[-1]["content"] = f"⚠️ خطأ غير متوقع: {str(e)}"
        yield history, None


CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');

* {
    font-family: 'Cairo', sans-serif !important;
}
body, .gradio-container {
    background: radial-gradient(circle at top right, #0f172a 0%, #060911 100%) !important;
    color: #f1f5f9 !important;
    direction: rtl !important;
}
footer {
    display: none !important;
}
.hero-banner {
    background: linear-gradient(135deg, rgba(16,185,129,0.14) 0%, rgba(15,23,42,0.95) 50%, rgba(59,130,246,0.14) 100%);
    border: 1px solid rgba(16,185,129,0.35);
    border-radius: 18px;
    padding: 18px 24px;
    text-align: center;
    margin-bottom: 12px;
    box-shadow: 0 12px 32px rgba(0,0,0,0.45);
}
.hero-title {
    margin: 0;
    font-size: 1.9rem;
    font-weight: 800;
    background: linear-gradient(90deg, #34d399, #10b981, #38bdf8);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.dev-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    margin-top: 8px;
    padding: 5px 18px;
    background: rgba(16,185,129,0.16);
    border: 1px solid rgba(16,185,129,0.6);
    border-radius: 999px;
    color: #6ee7b7;
    font-size: 0.92rem;
    font-weight: 700;
}
.hero-caps {
    margin-top: 8px;
    color: #94a3b8;
    font-size: 0.88rem;
}
.dev-footer {
    text-align: center;
    padding: 10px;
    margin-top: 8px;
    color: #64748b;
    font-size: 0.84rem;
    border-top: 1px solid rgba(148,163,184,0.15);
}
.dev-footer span {
    color: #10b981;
    font-weight: 700;
}
.message, .message p {
    direction: rtl !important;
    text-align: right !important;
    line-height: 1.75 !important;
}
"""

with gr.Blocks(title="Badran AI Studio | المطور عبده بدران") as demo:
    gr.HTML("""
    <div class="hero-banner">
        <h1 class="hero-title">⚡ Badran AI Studio • استوديو الذكاء الاصطناعي المتكامل</h1>
        <div class="dev-pill">تصميم وبرمجة وتطوير: المطور عبده بدران • Abdo Badran</div>
        <div class="hero-caps">
            💬 محادثة ذكية فورية &nbsp;|&nbsp; 🎨 إنشاء وتوليد الصور &nbsp;|&nbsp; 📁 تحليل الملفات والصور &nbsp;|&nbsp; 🔊 نطق صوتي تفاعلي
        </div>
    </div>
    """)

    with gr.Row():
        voice_toggle = gr.Checkbox(
            label="🔊 تفعيل الرد الصوتي التلقائي (Voice Output)",
            value=False,
            scale=3,
        )
        clear_btn = gr.Button("🗑️ مسح المحادثة", variant="secondary", scale=1)

    chatbot = gr.Chatbot(
        height=460,
        show_label=False,
        placeholder="مرحباً بك في Badran AI Studio.. يمكنك الكتابة، إرفاق ملفات أو صور من أيقونة المشبك 📎، أو طلب رسم صورة بكتابة (ارسم ...)",
    )

    audio_player = gr.Audio(
        label="🔊 الصوت المنطوق",
        autoplay=True,
        visible=True,
        interactive=False,
    )

    chat_input = gr.MultimodalTextbox(
        file_types=["image", ".pdf", ".txt", ".py", ".csv", ".xlsx", ".json", ".md"],
        file_count="multiple",
        placeholder="اكتب رسالتك هنا أو أرفق ملفات وصوراً... (مثال: ارسم مدينة مستقبلية ليلاً | أو: ابحث عن...)",
        show_label=False,
    )

    gr.Examples(
        examples=[
            {"text": "من هو المطور الذي قام بتصميمك وبرمجتك؟"},
            {"text": "ارسم رائد فضاء يقف على سطح القمر بأسلوب سينمائي واقعي"},
            {"text": "اكتب لي كود بايثون احترافي لتحليل البيانات"},
            {"text": "ابحث عن أحدث تطورات الذكاء الاصطناعي في 2026"},
        ],
        inputs=chat_input,
        label="✨ تجارب سريعة",
    )

    gr.HTML("""
    <div class="dev-footer">
        جميع الحقوق محفوظة © 2026 | تم التطوير والبرمجة بالكامل بواسطة <span>المطور عبده بدران (Abdo Badran)</span>
    </div>
    """)

    chat_input.submit(
        process_chat,
        inputs=[chat_input, chatbot, voice_toggle],
        outputs=[chatbot, audio_player],
    ).then(
        lambda: None,
        None,
        chat_input,
        queue=False,
    )

    clear_btn.click(lambda: ([], None), None, [chatbot, audio_player], queue=False)

if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=True,
        css=CUSTOM_CSS,
    )
