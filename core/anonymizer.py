import re
import json
import os
from natasha import Segmenter, NewsNERTagger, NewsEmbedding, Doc
from core.logger import setup_logger
from core.config import load_config

logger = setup_logger()

segmenter = Segmenter()
emb = NewsEmbedding()
ner_tagger = NewsNERTagger(emb)

# Словарь по умолчанию (если в конфиге ничего нет)
DEFAULT_SYSTEMS = ["Пиксо", "Сфера", "Фактор", "FO", "FS", "TFS", "КДО", "УКЭП", "МЧД"]

def anonymize_text(text: str, filepath: str):
    """Обезличивает текст и сохраняет карту замен."""
    mapping = {}
    counter = {"PER": 1, "ORG": 1, "SYS": 1, "PHONE": 1, "EMAIL": 1, "CONTRACT": 1}
    
    # Загружаем кастомный словарь из конфига
    cfg = load_config()
    custom_systems = cfg.get("custom_systems", DEFAULT_SYSTEMS)
    
    # 1. Ищем имена (PER) и организации (ORG) через Natasha
    doc = Doc(text)
    doc.segment(segmenter)
    doc.tag_ner(ner_tagger)
    
    for span in doc.spans:
        if span.type == "PER":
            name = span.text.strip(".,!?;:-—\"'() ")
            if name and name not in mapping:
                placeholder = f"[Сотрудник {counter['PER']}]"
                mapping[placeholder] = name
                pattern = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)")
                text = pattern.sub(placeholder, text)
                counter["PER"] += 1
                
        elif span.type == "ORG":
            org = span.text.strip(".,!?;:-—\"'() ")
            if org and org not in mapping:
                placeholder = f"[Организация {counter['ORG']}]"
                mapping[placeholder] = org
                pattern = re.compile(rf"(?<!\w){re.escape(org)}(?!\w)")
                text = pattern.sub(placeholder, text)
                counter["ORG"] += 1

    # 2. Ищем внутренние системы из конфига (регистронезависимо)
    for sys_name in custom_systems:
        if not sys_name.strip(): continue
        pattern = re.compile(rf"(?<!\w){re.escape(sys_name.strip())}(?!\w)", re.IGNORECASE)
        # Ищем все уникальные совпадения (чтобы сохранить регистр в map)
        matches = set(m.group(0) for m in pattern.finditer(text))
        for match in matches:
            placeholder = f"[Система {counter['SYS']}]"
            mapping[placeholder] = match
            text = re.sub(pattern, placeholder, text)
            counter["SYS"] += 1

    # 3. Regex для телефонов, почт и договоров
    patterns = {
        "PHONE": r"(\+7|8)[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}",
        "EMAIL": r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
        "CONTRACT": r"(?:договор|контракт|№)\s*[\w\-/]+"
    }
    
    for p_type, pattern in patterns.items():
        for match in set(re.findall(pattern, text, flags=re.IGNORECASE)):
            if match not in mapping.values():
                placeholder = f"[{p_type} {counter[p_type]}]"
                mapping[placeholder] = match
                text = text.replace(match, placeholder)
                counter[p_type] += 1

    # Сохраняем карту
    map_path = filepath.replace(".txt", "_map.json")
    with open(map_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)

    return text

def deanonymize_text(text: str, filepath: str):
    """Возвращает настоящие имена, аккуратно расставляя пробелы."""
    map_path = filepath.replace(".txt", "_map.json")
    if not os.path.exists(map_path):
        return text
        
    with open(map_path, "r", encoding="utf-8") as f:
        mapping = json.load(f)
        
    for placeholder in sorted(mapping.keys(), key=len, reverse=True):
        real_name = mapping[placeholder]
        
        # Обновленная регулярка, чтобы ловить [Организация N]
        match = re.match(r"\[(Сотрудник|Организация|Система|PHONE|EMAIL|CONTRACT)\s*(\d+)\]", placeholder)
        if match:
            prefix = match.group(1)
            num = match.group(2)
            
            if prefix == "Сотрудник":
                pattern = re.compile(rf"\[?\s*Сотрудник[а-я]*\s*{num}\s*\]?", re.IGNORECASE)
            elif prefix == "Организация":
                pattern = re.compile(rf"\[?\s*Организаци[а-я]*\s*{num}\s*\]?", re.IGNORECASE)
            elif prefix == "Система":
                pattern = re.compile(rf"\[?\s*Систем[а-я]*\s*{num}\s*\]?", re.IGNORECASE)
            else:
                pattern = re.compile(rf"\[?\s*{prefix}\s*{num}\s*\]?", re.IGNORECASE)
                
            def repl(m):
                matched = m.group(0)
                start, end = m.span()
                before = text[start-1] if start > 0 else ""
                after = text[end] if end < len(text) else ""
                
                lead = " " if matched.startswith(" ") else ""
                if not lead and before and not before.isspace() and before not in "([{\"'":
                    lead = " "
                    
                trail = " " if matched.endswith(" ") else ""
                if not trail and after and not after.isspace() and after not in ".,!?;:)]}\"'":
                    trail = " "
                    
                return f"{lead}{real_name}{trail}"
                
            text = pattern.sub(repl, text)
        else:
            text = text.replace(placeholder, real_name)
            
    return text