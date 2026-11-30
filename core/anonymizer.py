import re
import json
import os
import random
import string
from natasha import Segmenter, NewsNERTagger, NewsEmbedding, Doc
from core.logger import setup_logger
from core.config import load_config

logger = setup_logger()

segmenter = Segmenter()
emb = NewsEmbedding()
ner_tagger = NewsNERTagger(emb)

DEFAULT_SYSTEMS = ["Пиксо", "Сфера", "Фактор", "FO", "FS", "TFS", "КДО", "УКЭП", "МЧД"]

def _generate_hash(length=3):
    """Генерирует случайный набор заглавных букв, например 'XQZ'"""
    return ''.join(random.choices(string.ascii_uppercase, k=length))

def anonymize_text(text: str, filepath: str):
    mapping = {}
    used_aliases = set()
    
    cfg = load_config()
    custom_systems = cfg.get("custom_systems", DEFAULT_SYSTEMS)
    
    # 1. Natasha (Имена, Организации и Города)
    doc = Doc(text)
    doc.segment(segmenter)
    doc.tag_ner(ner_tagger)
    
    for span in doc.spans:
        if span.type in ("PER", "ORG", "LOC"): # <--- Добавили LOC (Города)
            name = span.text.strip(".,!?;:-—\"'() ")
            if name and name not in mapping.values():
                prefix = "PERSON" if span.type == "PER" else ("ORG" if span.type == "ORG" else "LOC")
                
                placeholder = f"[{prefix}_{_generate_hash()}]"
                while placeholder in used_aliases:
                    placeholder = f"[{prefix}_{_generate_hash()}]"
                used_aliases.add(placeholder)
                
                mapping[placeholder] = name
                pattern = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)")
                text = pattern.sub(placeholder, text)

    # 2. Внутренние системы
    for sys_name in custom_systems:
        if not sys_name.strip(): continue
        pattern = re.compile(rf"(?<!\w){re.escape(sys_name.strip())}(?!\w)", re.IGNORECASE)
        matches = set(m.group(0) for m in pattern.finditer(text))
        for match in matches:
            if match not in mapping.values():
                placeholder = f"[SYS_{_generate_hash()}]"
                while placeholder in used_aliases:
                    placeholder = f"[SYS_{_generate_hash()}]"
                used_aliases.add(placeholder)
                
                mapping[placeholder] = match
                text = re.sub(pattern, placeholder, text)

    # 3. Регулярные выражения
    patterns = {
        "URL": r"https?://[^\s]+",
        "EMAIL": r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
        "PHONE": r"(\+7|8)[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}",
        "TASK": r"\b[A-Z]{2,5}-\d+\b|\B#\d{2,6}\b",
        "DATE": r"\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b|\b\d{1,2}\s+(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\b",
        
        # Микросервисы и технические названия (kebab-case, snake_case, CamelCase)
        "TECH": r"\b[a-zA-Z]+[-_][a-zA-Z0-9_-]+\b|\b[a-z]+[A-Z][a-zA-Z0-9]*\b",
        
        # АНГЛИЙСКИЕ СЛОВА (Закомментируй строку ниже, если хочешь их прятать)
        "ENG": r"\b[a-zA-Z]{4,}\b" 
    }
    
    for p_type, pattern in patterns.items():
        for match in set(re.findall(pattern, text, flags=re.IGNORECASE)):
            if match and match not in mapping.values():
                placeholder = f"[{p_type}_{_generate_hash()}]"
                while placeholder in used_aliases:
                    placeholder = f"[{p_type}_{_generate_hash()}]"
                used_aliases.add(placeholder)
                
                mapping[placeholder] = match
                text = text.replace(match, placeholder)

    map_path = filepath.replace(".txt", "_map.json")
    with open(map_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)

    return text

def deanonymize_text(text: str, filepath: str):
    map_path = filepath.replace(".txt", "_map.json")
    if not os.path.exists(map_path):
        return text
        
    with open(map_path, "r", encoding="utf-8") as f:
        mapping = json.load(f)
        
    for placeholder in sorted(mapping.keys(), key=len, reverse=True):
        real_name = mapping[placeholder]
        
        # Обновили регулярку для новых тегов (LOC, TECH, ENG)
        match = re.match(r"\[(PERSON|ORG|LOC|SYS|URL|EMAIL|PHONE|TASK|DATE|TECH|ENG)_([A-Z]+)\]", placeholder)
        if match:
            prefix = match.group(1)
            alias = match.group(2)
            
            pattern = re.compile(rf"\[?\s*{prefix}[_\s]*{alias}\s*\]?", re.IGNORECASE)
                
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