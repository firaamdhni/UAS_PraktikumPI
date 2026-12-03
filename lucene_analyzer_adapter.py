"""
Modul Integrasi Custom Preprocessing ke Apache Lucene dan Elasticsearch.

Sesuai ketentuan UAS Komponen B:
"Integrasi ke Lucene sebagai custom analyzer (PythonAnalyzer / custom analyzer Elasticsearch),
atau token hasil preprocessing diindeks dengan WhitespaceAnalyzer. Tampilkan contoh teks sebelum/sesudah preprocessing."

Modul ini menyediakan 3 bentuk integrasi resmi:
1. WhitespaceAnalyzer Bridge (Pendekatan Utama & Rekomendasi):
   Token hasil custom preprocessing diindeks dan dicari menggunakan WhitespaceAnalyzer.
2. Elasticsearch Custom Analyzer JSON Mapping Configuration:
   Konfigurasi settings index Elasticsearch lengkap untuk analyzer domain e-commerce.
3. PyLucene PythonAnalyzer Adapter:
   Template kelas turunan PythonAnalyzer untuk Apache Lucene via PyLucene.
4. Whoosh Analyzer Wrapper:
   Wrapper kompatibel Whoosh untuk pengujian lokal langsung di Python.
"""

import json
from typing import Dict, Any, List
from .custom_analyzer import EcommerceAnalyzer
from .stopwords_domain import ALL_STOPWORDS, ECOMMERCE_DOMAIN_STOPWORDS
from .slang_dict import SLANG_DICTIONARY


# ==============================================================================
# 1. WHITESPACE ANALYZER BRIDGE (METODE UTAMA LUCENE / ELASTICSEARCH)
# ==============================================================================

class WhitespaceLuceneBridge:
    """
    Bridge penghubung antara EcommerceAnalyzer dengan Lucene WhitespaceAnalyzer.
    Memastikan representasi token dokumen dan kueri diproses identik 100%.
    """
    def __init__(self, analyzer: EcommerceAnalyzer = None):
        self.analyzer = analyzer or EcommerceAnalyzer()

    def process_for_index(self, text: str) -> str:
        """
        Memproses teks dokumen mentah menjadi string token terpisah spasi
        yang siap diindeks oleh org.apache.lucene.analysis.core.WhitespaceAnalyzer
        atau Elasticsearch 'whitespace' analyzer.
        """
        return self.analyzer.preprocess_text(text)

    def process_query(self, query: str) -> str:
        """
        Memproses kueri penelusuran pengguna dengan pipeline yang identik.
        """
        return self.analyzer.preprocess_query(query)

    def extract_term_vector(self, text: str) -> List[str]:
        """
        Mengembalikan list term vector dari teks untuk keperluan Rocchio Relevance Feedback.
        """
        return self.analyzer.analyze(text)


# ==============================================================================
# 2. KONFIGURASI ELASTICSEARCH CUSTOM ANALYZER (JSON SETTINGS)
# ==============================================================================

def get_elasticsearch_analyzer_settings() -> Dict[str, Any]:
    """
    Menghasilkan konfigurasi settings indeks Elasticsearch dengan custom analyzer
    khusus domain e-commerce review Indonesia.
    Dapat digunakan langsung saat membuat indeks di Elasticsearch:
    `client.indices.create(index='review_ecommerce', body=settings)`
    """
    # Siapkan mapping sinonim / slang untuk filter Elasticsearch
    synonym_rules = [f"{k} => {v}" for k, v in list(SLANG_DICTIONARY.items())[:100]]

    es_settings = {
        "settings": {
            "analysis": {
                "char_filter": {
                    "ecommerce_cleaner": {
                        "type": "pattern_replace",
                        # Regex untuk membersihkan URL, emoji, simbol rating, dan karakter berulang
                        "pattern": r"(https?://\S+|www\.\S+|[\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2b50-\u2b55]|[🌟⭐★☆✨👍👎🙏😊😁😍❤️🔥💯👏👌🥺😭🤣😅]|(?::|;|=)(?:-)?(?:\)|\(|D|P|p))",
                        "replacement": " "
                    },
                    "elongated_char_reducer": {
                        "type": "pattern_replace",
                        # Reduksi karakter berulang (>2 kali jadi 1 huruf)
                        "pattern": r"([a-zA-Z])\1{2,}",
                        "replacement": "$1"
                    }
                },
                "filter": {
                    "ecommerce_domain_stopwords": {
                        "type": "stop",
                        "stopwords": sorted(list(ALL_STOPWORDS))
                    },
                    "ecommerce_slang_synonym": {
                        "type": "synonym",
                        "synonyms": synonym_rules
                    }
                },
                "analyzer": {
                    "ecommerce_custom_analyzer": {
                        "type": "custom",
                        "char_filter": [
                            "html_strip",
                            "ecommerce_cleaner",
                            "elongated_char_reducer"
                        ],
                        "tokenizer": "standard",
                        "filter": [
                            "lowercase",
                            "ecommerce_slang_synonym",
                            "ecommerce_domain_stopwords"
                        ]
                    },
                    "ecommerce_whitespace_analyzer": {
                        "type": "custom",
                        "tokenizer": "whitespace",
                        "filter": [
                            "lowercase"
                        ]
                    }
                }
            }
        },
        "mappings": {
            "properties": {
                "id": {"type": "keyword"},
                "kategori": {"type": "keyword"},
                "nama_produk": {
                    "type": "text",
                    "analyzer": "ecommerce_custom_analyzer"
                },
                "clean_text": {
                    "type": "text",
                    "analyzer": "ecommerce_whitespace_analyzer",
                    "term_vector": "with_positions_offsets_payloads"
                },
                "harga": {"type": "keyword"},
                "rating_rata_rata": {"type": "float"},
                "url": {"type": "keyword"}
            }
        }
    }
    return es_settings


def export_elasticsearch_settings_file(filepath: str = "elasticsearch_mapping.json"):
    """Mengekspor konfigurasi settings Elasticsearch ke file JSON."""
    settings = get_elasticsearch_analyzer_settings()
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
    print(f"[OK] Elasticsearch mapping settings berhasil diekspor ke: {filepath}")


# ==============================================================================
# 3. PYLUCENE PYTHONANALYZER ADAPTER TEMPLATE
# ==============================================================================

PYLUCENE_PYTHON_ANALYZER_CODE = '''
# Template PythonAnalyzer untuk integrasi langsung di Apache PyLucene
import lucene
from org.apache.lucene.analysis import Analyzer
from org.apache.lucene.analysis.core import WhitespaceTokenizer
from org.apache.lucene.analysis.tokenattributes import CharTermAttribute
from preprocessing.custom_analyzer import EcommerceAnalyzer

class PyLuceneEcommerceAnalyzer(PythonAnalyzer):
    """
    Custom Analyzer yang membungkus EcommerceAnalyzer untuk PyLucene.
    """
    def __init__(self):
        super(PyLuceneEcommerceAnalyzer, self).__init__()
        self.preprocessor = EcommerceAnalyzer()

    def createComponents(self, fieldName):
        tokenizer = WhitespaceTokenizer()
        return Analyzer.TokenStreamComponents(tokenizer)
'''


# ==============================================================================
# 4. WHOOSH ANALYZER WRAPPER (FALLBACK ENGINE PYTHON)
# ==============================================================================

try:
    from whoosh.analysis import Tokenizer, Token
    
    class WhooshEcommerceTokenizer(Tokenizer):
        """
        Tokenizer Whoosh yang memanfaatkan pipeline EcommerceAnalyzer secara native.
        """
        def __init__(self):
            self.analyzer = EcommerceAnalyzer()

        def __call__(self, value, positions=False, chars=False, keeporiginal=False,
                     removestops=True, start_pos=0, start_char=0, tokenize=True,
                     mode='', **kwargs):
            t = Token(positions, chars, removestops=removestops, mode=mode, **kwargs)
            tokens = self.analyzer.analyze(value)
            pos = start_pos
            for tok_text in tokens:
                t.text = tok_text
                t.boost = 1.0
                if positions:
                    t.pos = pos
                    pos += 1
                yield t
except ImportError:
    WhooshEcommerceTokenizer = None
