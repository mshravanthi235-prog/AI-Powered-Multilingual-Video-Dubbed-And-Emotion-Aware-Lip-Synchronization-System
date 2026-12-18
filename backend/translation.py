from transformers import AutoTokenizer, AutoModelForSeq2SeqLM


LANGUAGE_CODES = {
    "English": "eng_Latn",
    "Hindi": "hin_Deva",
    "Kannada": "kan_Knda",
    "Telugu": "tel_Telu",
    "Tamil": "tam_Taml",
    "Malayalam": "mal_Mlym",
    "Bengali": "ben_Beng",
    "Marathi": "mar_Deva"
}


SOURCE_LANGUAGE_CODES = {
    "en": "eng_Latn",
    "hi": "hin_Deva",
    "kn": "kan_Knda",
    "te": "tel_Telu",
    "ta": "tam_Taml",
    "ml": "mal_Mlym",
    "bn": "ben_Beng",
    "mr": "mar_Deva"
}


MODEL_NAME = "facebook/nllb-200-distilled-600M"


tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)


def translate_text(text, target_language, source_language="en"):

    if not text or not text.strip():
        return ""

    target_code = LANGUAGE_CODES.get(
        target_language,
        "eng_Latn"
    )

    source_code = SOURCE_LANGUAGE_CODES.get(
        source_language,
        "eng_Latn"
    )

    if source_code == target_code:
        return text

    tokenizer.src_lang = source_code

    inputs = tokenizer(
        text,
        return_tensors="pt",
        padding=True
    )

    target_language_token = tokenizer.convert_tokens_to_ids(
        target_code
    )

    translated_tokens = model.generate(
        **inputs,
        forced_bos_token_id=target_language_token,
        max_length=512
    )

    translated_text = tokenizer.batch_decode(
        translated_tokens,
        skip_special_tokens=True
    )[0]

    return translated_text
