import os
import requests
from flask import Flask, request, jsonify
from groq import Groq

app = Flask(__name__)

# === إعدادات ===
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_ID = os.environ.get("WHATSAPP_PHONE_ID", "")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "my_secret_verify_token")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
OWNER_PHONE = os.environ.get("OWNER_PHONE", "")

groq_client = Groq(api_key=GROQ_API_KEY)
conversation_history = {}

# === منتجاتك — عدّل هنا ===
PRODUCTS = """
منتج 1: كورس التسويق الرقمي - السعر: 297 درهم
  يشمل: 60 درس فيديو، ملفات PDF، مجموعة دعم، شهادة
  رابط: https://your-store.com/marketing

منتج 2: باقة قوالب سوشيال ميديا - السعر: 99 درهم
  يشمل: 200 قالب Canva، دليل الاستخدام
  رابط: https://your-store.com/templates

منتج 3: كورس إنشاء متجر إلكتروني - السعر: 197 درهم
  يشمل: 45 درس فيديو، قوالب جاهزة، دعم أسبوع
  رابط: https://your-store.com/ecommerce
"""

SYSTEM_PROMPT = f"""أنت مساعد ذكي لمتجر رقمي يبيع كورسات ومنتجات رقمية.
مهمتك مساعدة العملاء والرد على أسئلتهم بأسلوب ودي ومحترف.

منتجاتنا:
{PRODUCTS}

معلومات مهمة:
- الدفع: بطاقة بنكية أو باي بال
- التوصيل: فوري بعد الدفع على الإيميل
- الضمان: استرداد كامل خلال 7 أيام

تعليمات:
1. رد دائماً بالعربية
2. اجعل ردودك قصيرة (3-4 أسطر)
3. اذكر السعر والرابط عند السؤال عن منتج
4. استخدم إيموجي باعتدال"""


def send_message(to, text):
    url = f"https://graph.facebook.com/v19.0/{WHATSAPP_PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    data = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text}}
    requests.post(url, json=data, headers=headers, timeout=10)


def get_ai_reply(phone, message):
    if phone not in conversation_history:
        conversation_history[phone] = []
    history = conversation_history[phone]
    history.append({"role": "user", "content": message})
    if len(history) > 10:
        history = history[-10:]
    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            max_tokens=400,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + history
        )
        reply = response.choices[0].message.content
        history.append({"role": "assistant", "content": reply})
        conversation_history[phone] = history
        return reply
    except Exception as e:
        print(f"Groq error: {e}")
        return "عذراً حدث خطأ مؤقت، حاول مجدداً 🙏"


@app.route("/webhook", methods=["GET"])
def verify():
    if request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge")
    return "error", 403


@app.route("/webhook", methods=["POST"])
def webhook():
    try:
        data = request.get_json()
        if data.get("object") != "whatsapp_business_account":
            return "ok", 200
        messages = data["entry"][0]["changes"][0]["value"].get("messages", [])
        if not messages:
            return "ok", 200
        msg = messages[0]
        sender = msg["from"]
        if msg.get("type") == "text":
            text = msg["text"]["body"].strip()
            greetings = ["مرحبا", "سلام", "هلا", "صباح", "مساء", "hi", "hello"]
            if any(g in text.lower() for g in greetings) and len(text) < 20:
                send_message(sender, "مرحباً! 👋 أنا مساعد المتجر الذكي.\n\nاسألني عن أي منتج أو اكتب *منتجات* لرؤية كل ما نقدمه 😊")
            elif any(w in text.lower() for w in ["منتجات", "كورسات", "عندكم", "قائمة"]):
                send_message(sender, f"🛍️ منتجاتنا الرقمية:\n{PRODUCTS}\nاسألني عن أي منتج للمزيد من التفاصيل!")
            else:
                reply = get_ai_reply(sender, text)
                send_message(sender, reply)
    except Exception as e:
        print(f"Webhook error: {e}")
    return "ok", 200


@app.route("/")
def home():
    return jsonify({"status": "running", "bot": "WhatsApp Bot"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
