"""
Custom Analyzer khusus Kategori Review Produk E-Commerce.
Dirancang untuk sistem Penelusuran Informasi (Information Retrieval) menggunakan Lucene / Elasticsearch.

Tahapan Pipeline:
1. Cleaning (HTML, URL, Emoji, Rating Symbols, Text Emoticons)
2. Elongated Characters Reduction (e.g. 'baguuusss' -> 'bagus')
3. Case Folding (Lowercase)
4. Slang & Abbreviation Normalization (Kamus e-commerce Indonesia)
5. Tokenization (Ekstraksi kata alfabet bermakna)
6. Custom Domain Stopword Removal (Sastrawi + Domain E-Commerce)
7. Stemming (Sastrawi Nazief & Adriani dengan Memoization Cache)
8. Output Formatting (List Token & String untuk WhitespaceAnalyzer)
"""

import re
import html
from typing import List, Dict, Any, Optional
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

from .slang_dict import SLANG_DICTIONARY
from .stopwords_domain import ALL_STOPWORDS, ECOMMERCE_DOMAIN_STOPWORDS, STANDARD_INDONESIAN_STOPWORDS


class EcommerceAnalyzer:
    """
    Custom Analyzer yang dirancang khusus untuk memproses ulasan produk e-commerce.
    Dapat dipakai identik untuk proses pengindeksan dokumen (indexing) maupun pemrosesan kueri (search query).
    """

    def __init__(
        self,
        use_stemming: bool = True,
        use_slang_normalization: bool = True,
        use_domain_stopwords: bool = True,
        custom_stopwords: Optional[set] = None
    ):
        self.use_stemming = use_stemming
        self.use_slang_normalization = use_slang_normalization
        self.use_domain_stopwords = use_domain_stopwords

        # Setup Stopwords
        if custom_stopwords is not None:
            self.stopwords = set(custom_stopwords)
        elif self.use_domain_stopwords:
            self.stopwords = set(ALL_STOPWORDS)
        else:
            self.stopwords = set(STANDARD_INDONESIAN_STOPWORDS)

        # Setup Stemmer dengan Memoization Cache untuk efisiensi tinggi
        self.stem_cache: Dict[str, str] = {}
        if self.use_stemming:
            factory = StemmerFactory()
            self.stemmer = factory.create_stemmer()
        else:
            self.stemmer = None

        # Regex pre-compilation untuk performa maksimal
        self.html_pattern = re.compile(r"<[^>]+>")
        self.url_pattern = re.compile(r"https?://\S+|www\.\S+")
        self.emoji_pattern = re.compile(
            r"[\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2300-\u23ff]|[\u2b50-\u2b55]"
            r"|[🌟⭐★☆✨👍👎🙏😊😁😍❤️🔥💯👏👌🥺😭🤣😅]"
        )
        self.emoticon_pattern = re.compile(
            r"(?::|;|=)(?:-)?(?:\)|\(|D|P|p|O|o|\\|/|\*|3)|<3|\^\^|\bXD\b|\bxd\b",
            re.IGNORECASE
        )
        self.elongated_pattern = re.compile(r"([a-zA-Z])\1{2,}")
        self.punctuation_pattern = re.compile(r"[^a-zA-Z0-9\s]")
        self.whitespace_pattern = re.compile(r"\s+")

    def clean_text(self, text: str) -> str:
        """
        Membersihkan teks dari sisa tag HTML, URL, emoji, simbol rating,
        emoticon teks, tanda baca berlebih, dan reduksi karakter berulang.
        """
        if not text or not isinstance(text, str):
            return ""

        # 1. Decode HTML entities & buang tag HTML
        text = html.unescape(text)
        text = self.html_pattern.sub(" ", text)

        # 2. Buang URL web
        text = self.url_pattern.sub(" ", text)

        # 3. Buang emoji & simbol rating/bintang
        text = self.emoji_pattern.sub(" ", text)

        # 4. Buang emoticon teks
        text = self.emoticon_pattern.sub(" ", text)

        # 5. Reduksi karakter berulang (> 2 kali berturut-turut diubah menjadi 1 huruf)
        # Contoh: 'baguuusssss' -> 'bagus', 'bangetttt' -> 'banget', 'jeleeeek' -> 'jelek'
        text = self.elongated_pattern.sub(r"\1", text)

        # 6. Ganti tanda baca dan simbol non-alphanumeric dengan spasi
        text = self.punctuation_pattern.sub(" ", text)

        # 7. Normalisasi spasi
        text = self.whitespace_pattern.sub(" ", text).strip()

        return text

    def case_fold(self, text: str) -> str:
        """Mengubah seluruh huruf menjadi lowercase."""
        return text.lower()

    def normalize_slang(self, tokens: List[str]) -> List[str]:
        """
        Menormalkan slang, singkatan belanja online, dan kata tidak baku ke bentuk baku.
        """
        if not self.use_slang_normalization:
            return tokens

        normalized_tokens = []
        for token in tokens:
            if token in SLANG_DICTIONARY:
                replacement = SLANG_DICTIONARY[token]
                # Jika pengganti terdiri dari lebih dari 1 kata (misal 'bayar di tempat')
                sub_tokens = replacement.split()
                normalized_tokens.extend(sub_tokens)
            else:
                normalized_tokens.append(token)
        return normalized_tokens

    def tokenize(self, text: str) -> List[str]:
        """
        Memecah teks menjadi token kata.
        Mempertahankan token alfabet dengan panjang minimal 2 karakter.
        """
        raw_tokens = text.split()
        tokens = [t for t in raw_tokens if len(t) >= 2 and t.isalpha()]
        return tokens

    def remove_stopwords(self, tokens: List[str]) -> List[str]:
        """
        Menyaring kata henti (stopwords) umum Bahasa Indonesia dan kata henti khusus e-commerce.
        """
        return [t for t in tokens if t not in self.stopwords]

    def stem(self, tokens: List[str]) -> List[str]:
        """
        Mengubah kata ke bentuk kata dasar menggunakan Sastrawi Nazief & Adriani
        dengan memoization cache untuk kecepatan tinggi.
        """
        if not self.use_stemming or not self.stemmer:
            return tokens

        stemmed_tokens = []
        for token in tokens:
            if token not in self.stem_cache:
                self.stem_cache[token] = self.stemmer.stem(token)
            stemmed_val = self.stem_cache[token]
            if stemmed_val and len(stemmed_val) >= 2:
                stemmed_tokens.append(stemmed_val)
            elif not stemmed_val:
                stemmed_tokens.append(token)

        # Post-stemming stopword filter: jika kata dasar menjadi stopword
        return [t for t in stemmed_tokens if t not in self.stopwords]

    def analyze(self, text: str) -> List[str]:
        """
        Menjalankan pipeline preprocessing lengkap dari teks mentah ke list token bersih.
        Pipeline ini identik untuk proses pengindeksan dokumen maupun pencarian kueri.
        
        Alur:
        Raw Text -> Cleaning -> Case Folding -> Tokenize -> Slang Normalization 
                 -> Stopword Removal -> Stemming -> Final Filtered Tokens
        """
        if not text:
            return []

        # 1. Cleaning khusus e-commerce
        cleaned = self.clean_text(text)

        # 2. Case Folding
        lowered = self.case_fold(cleaned)

        # 3. Tokenisasi awal
        tokens = self.tokenize(lowered)

        # 4. Normalisasi Slang & Singkatan Belanja Online
        normalized_tokens = self.normalize_slang(tokens)

        # 5. Stopword Removal (Standar + Domain E-commerce)
        filtered_tokens = self.remove_stopwords(normalized_tokens)

        # 6. Stemming (Sastrawi dengan Cache)
        stemmed_tokens = self.stem(filtered_tokens)

        return stemmed_tokens

    def preprocess_text(self, text: str) -> str:
        """
        Mengembalikan teks hasil preprocessing sebagai satu string token dipisahkan spasi.
        String ini siap diumpankan ke Lucene WhitespaceAnalyzer atau Elasticsearch whitespace analyzer.
        """
        tokens = self.analyze(text)
        return " ".join(tokens)

    def preprocess_query(self, query: str) -> str:
        """
        Memproses string kueri pencarian dengan pipeline yang IDENTIK dengan indeks.
        """
        return self.preprocess_text(query)

    def preprocess_document(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        """
        Memproses satu dokumen produk e-commerce mentah menjadi dokumen bersih.
        Menggabungkan nama produk, kategori, dan seluruh teks ulasan menjadi satu korpus teks bersih.
        """
        nama_produk = doc.get("nama_produk", "")
        kategori = doc.get("kategori", "")
        
        # Ekstrak seluruh teks ulasan pembeli
        ulasan_list = doc.get("ulasan", [])
        komentar_texts = []
        clean_ulasan = []
        
        for u in ulasan_list:
            raw_komentar = u.get("komentar", "")
            if raw_komentar:
                komentar_texts.append(raw_komentar)
                clean_komentar_str = self.preprocess_text(raw_komentar)
                clean_u = dict(u)
                clean_u["komentar_clean"] = clean_komentar_str
                clean_ulasan.append(clean_u)
        
        # Gabungkan teks nama produk, kategori, dan semua ulasan menjadi representasi dokumen lengkap
        combined_raw_text = f"{nama_produk} {kategori} " + " ".join(komentar_texts)
        
        # Preprocessing nama produk
        clean_nama_produk = self.preprocess_text(nama_produk)
        
        # Preprocessing seluruh dokumen
        clean_combined_text = self.preprocess_text(combined_raw_text)
        tokens = self.analyze(combined_raw_text)

        processed_doc = {
            "id": doc.get("id"),
            "kategori": kategori,
            "nama_produk": nama_produk,
            "nama_produk_clean": clean_nama_produk,
            "harga": doc.get("harga"),
            "rating_rata_rata": doc.get("rating_rata_rata"),
            "url": doc.get("url"),
            "jumlah_ulasan": len(clean_ulasan),
            "ulasan": clean_ulasan,
            # Field utama untuk diindeks oleh Lucene / Elasticsearch dengan WhitespaceAnalyzer
            "clean_text": clean_combined_text,
            "tokens": tokens,
            "token_count": len(tokens)
        }
        
        return processed_doc
