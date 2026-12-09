import datetime
import json
import os
from ddgs import DDGS
from custom_model import classify_local_text

RECORDS_FILE = "agent_database.json"

def search_internet(query: str) -> str:
    """البحث الفوري في الإنترنت لجلب أحدث المعلومات والأخبار."""
    try:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, region="eg-ar", max_results=5):
                results.append(f"• {r.get('title', '')}: {r.get('body', '')}")
        return "\n".join(results) if results else "لم يتم العثور على نتائج مطابقة."
    except Exception as e:
        return f"تعذر البحث حالياً بسبب الشبكة ({str(e)})."

def analyze_with_custom_nn(text: str) -> str:
    """تحليل النص باستخدام شبكة PyTorch العصبية المبنية من الصفر."""
    try:
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        if not lines:
            return "الرجاء إدخال نص للتحليل."
        outputs = []
        for line in lines:
            res = classify_local_text(line)
            outputs.append(f"- «{line}» ← {res}")
        return "\n".join(outputs)
    except Exception as e:
        return f"خطأ في النموذج المحلي: {str(e)}"

def save_record(title: str, category: str = "عام / ميداني", priority: str = "عاجل") -> str:
    """حفظ مهمة أو شكوى أو ملاحظة في قاعدة بيانات محلية منظمة."""
    try:
        records = []
        if os.path.exists(RECORDS_FILE):
            with open(RECORDS_FILE, "r", encoding="utf-8") as f:
                records = json.load(f)

        new_entry = {
            "id": len(records) + 1,
            "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "category": category,
            "priority": priority,
            "title": title,
        }
        records.insert(0, new_entry)

        with open(RECORDS_FILE, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)

        return f"✅ تم الحفظ بنجاح (رقم #{new_entry['id']}): {title} [{category} - {priority}]"
    except Exception as e:
        return f"⚠️ خطأ أثناء الحفظ: {str(e)}"

def get_all_records() -> str:
    """استعراض جميع السجلات والمهام المحفوظة."""
    if not os.path.exists(RECORDS_FILE):
        return "السجل فارغ حالياً."
    try:
        with open(RECORDS_FILE, "r", encoding="utf-8") as f:
            records = json.load(f)
        if not records:
            return "السجل فارغ حالياً."
        lines = [
            f"#{r['id']} | [{r['priority']}] ({r['category']}) - {r['title']} ({r['date']})"
            for r in records
        ]
        return "\n".join(lines)
    except Exception as e:
        return f"خطأ في قراءة السجل: {str(e)}"
