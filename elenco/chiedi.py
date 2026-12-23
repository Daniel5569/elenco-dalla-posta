"""Una domanda al modello, con una seconda possibilita' se la risposta non ha la forma giusta."""
import json
import re

from pydantic import ValidationError

from .motori import ErroreMotore


def chiedi(motore, istruzioni, testo, modello, tipo, immagini=()):
    schema = modello.model_json_schema()
    istruzioni = f"{istruzioni}\n\nRispondi SOLO con un oggetto JSON che rispetta questo schema:\n{json.dumps(schema, ensure_ascii=False)}"
    for tentativo in (1, 2):
        try:
            grezzo = motore.chiedi(istruzioni, testo, schema, tipo, immagini)
            m = re.search(r"\{.*\}", grezzo, re.S)
            return modello.model_validate_json(m[0] if m else grezzo)
        except ValidationError:
            continue
        except ErroreMotore:
            if tentativo == 2:
                raise
    raise ErroreMotore("Il modello non ha risposto nella forma giusta, due volte di seguito.")
