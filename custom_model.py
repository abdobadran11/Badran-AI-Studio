import os
import re
import torch
import torch.nn as nn
import torch.optim as optim

MODEL_PATH = "my_custom_ai.pth"

TRAINING_DATA = [
    ("الميه قاطعة في الشارع من امبارح", 0),
    ("النور بيقطع كل يوم ومفيش كهرباء", 0),
    ("المجاري طفحت والوضع صعب جدا", 0),
    ("الماسورة اتكسرت والميه غرقت الشارع", 0),
    ("الزبالة مالية الشارع والريحة وحشة", 1),
    ("تراكم القمامة قدام المدرسة كارثة", 1),
    ("مفيش صناديق نظافة في المنطقة", 1),
    ("حرق القمامة عامل دخان وتلوث", 1),
    ("الطريق كله حفر ومكسر والعربيات باظت", 2),
    ("الزحمة عند المزلقان لا تطاق", 2),
    ("مفيش مواصلات بالليل خالص", 2),
    ("الاسفلت بايظ خالص في الطريق الرئيسي", 2),
    ("شكرا على رصف الطريق الجديد مجهود ممتاز", 3),
    ("تم افتتاح المخبز والخدمة محترمة جدا", 3),
    ("تحسن كبير في مستوى النظافة النهاردة", 3),
    ("مجهود رائع في تطوير الحي", 3),
]

LABELS_MAP = {
    0: "مشكلة مرافق (مياه / كهرباء / صرف) 🔴",
    1: "مشكلة نظافة وبيئة 🟠",
    2: "مشكلة طرق ومواصلات 🟡",
    3: "إشادة وإنجاز إيجابي 🟢",
}

def clean_text(text: str):
    text = re.sub(r"[^\w\s]", "", text)
    return text.split()

def encode_sentence(sentence: str, vocab: dict, max_len: int = 12):
    tokens = [vocab.get(w, vocab["<UNK>"]) for w in clean_text(sentence)]
    tokens = tokens[:max_len] + [0] * max(0, max_len - len(tokens))
    return torch.tensor(tokens, dtype=torch.long)

class MyCustomBrain(nn.Module):
    def __init__(self, vocab_size: int, embed_dim: int = 16, num_classes: int = 4):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=0)
        self.fc1 = nn.Linear(embed_dim, 32)
        self.relu = nn.ReLU()
        self.fc2 = nn.Linear(32, num_classes)

    def forward(self, x):
        embedded = self.embedding(x)
        pooled = embedded.mean(dim=1)
        out = self.relu(self.fc1(pooled))
        return self.fc2(out)

def train_and_save_model():
    vocab = {"<PAD>": 0, "<UNK>": 1}
    for sentence, _ in TRAINING_DATA:
        for word in clean_text(sentence):
            if word not in vocab:
                vocab[word] = len(vocab)

    model = MyCustomBrain(vocab_size=len(vocab), embed_dim=16, num_classes=len(LABELS_MAP))
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=0.02)

    X_train = torch.stack([encode_sentence(s, vocab) for s, _ in TRAINING_DATA])
    y_train = torch.tensor([label for _, label in TRAINING_DATA], dtype=torch.long)

    print("🚀 جاري بناء وتدريب نموذج PyTorch الخاص بك من الصفر...")
    for epoch in range(180):
        optimizer.zero_grad()
        outputs = model(X_train)
        loss = criterion(outputs, y_train)
        loss.backward()
        optimizer.step()

    torch.save({"model_state": model.state_dict(), "vocab": vocab}, MODEL_PATH)
    print(f"✅ تم حفظ النموذج بنجاح في: {MODEL_PATH}")
    return model, vocab

def load_or_train():
    if not os.path.exists(MODEL_PATH):
        return train_and_save_model()
    checkpoint = torch.load(MODEL_PATH, map_location=torch.device("cpu"))
    vocab = checkpoint["vocab"]
    model = MyCustomBrain(vocab_size=len(vocab), embed_dim=16, num_classes=len(LABELS_MAP))
    model.load_state_dict(checkpoint["model_state"])
    model.eval()
    return model, vocab

def classify_local_text(text: str) -> str:
    model, vocab = load_or_train()
    model.eval()
    with torch.no_grad():
        encoded = encode_sentence(text, vocab).unsqueeze(0)
        prediction = model(encoded)
        probabilities = torch.softmax(prediction, dim=1)
        confidence, predicted_class = torch.max(probabilities, dim=1)
        label = LABELS_MAP[predicted_class.item()]
        conf_pct = round(confidence.item() * 100, 1)
        return f"التصنيف المحلي (PyTorch): **{label}** (نسبة الثقة: {conf_pct}%)"

if __name__ == "__main__":
    train_and_save_model()
    print(classify_local_text("الماسورة اتكسرت والميه غرقت الشارع"))
