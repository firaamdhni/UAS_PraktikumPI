"""
Modul Daftar Stopwords Domain Khusus E-Commerce Indonesia.
Menggabungkan Stopwords Bahasa Indonesia standar dari Sastrawi
dengan kata-kata henti khusus konteks transaksi, logistik, ekspedisi,
dan basa-basi ulasan belanja online.
"""

from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory

# Stopwords standar Bahasa Indonesia dari Sastrawi
_factory = StopWordRemoverFactory()
_raw_sastrawi_stopwords = set(_factory.get_stop_words())

# Kata-kata yang ADA di stopwords Sastrawi umum, tetapi SANGAT KRUSIAL
# untuk intent penelusuran produk e-commerce (misalnya ukuran, kualitas, kondisi).
# Kata-kata ini di-whitelist agar TIDAK dibuang saat pencarian produk e-commerce:
PRESERVED_PRODUCT_ATTRIBUTES = {
    "besar", "kecil", "panjang", "pendek", "tebal", "tipis",
    "baik", "baru", "luar", "dalam", "kurang"
}

STANDARD_INDONESIAN_STOPWORDS = _raw_sastrawi_stopwords - PRESERVED_PRODUCT_ATTRIBUTES

# Stopwords Tambahan Khusus Domain E-Commerce
ECOMMERCE_DOMAIN_STOPWORDS = {
    # 1. Pihak Transaksi & Platform Marketplace
    "lazada", "shopee", "tokopedia", "tiktok", "blibli", "bukalapak",
    "seller", "seler", "sellernya", "penjual", "buyer", "pembeli", "cust", "customer", "pelanggan",
    "toko", "tokonya", "admin", "adminnya", "mimin", "gan", "agan", "sis", "sista", "kak", "kakak",
    "bro", "bray", "om", "tante", "bos", "owner",
    
    # 2. Logistik, Ekspedisi & Pengiriman
    "kurir", "kurirnya", "ekspedisi", "pengiriman", "kirim", "kirimnya", "antar",
    "sampai", "sampenya", "tiba", "paket", "paketnya", "bungkus", "bungkusnya",
    "kemas", "kemasan", "packing", "packingan", "bubble", "wrap", "kardus", "box",
    "kotak", "plastik", "lakban", "resi", "lex", "jne", "jnt", "sicepat", "ninja",
    "anteraja", "pos", "tiki", "estimasi", "transit", "gudang",
    
    # 3. Transaksi & Status Belanja
    "pesan", "pesanan", "pesanannya", "order", "orderan", "ordernya", "beli",
    "checkout", "co", "transaksi", "langganan", "langgan", "tunggu", "tungguin",
    "langsung", "proses", "ongkos", "ongkir", "bayar", "cod",
    
    # 4. Ucapan, Basa-basi, Doa, & Rating Ulasan
    "terimakasih", "terima", "kasih", "makasih", "makasi", "thanks", "thank",
    "you", "tq", "thx", "trims", "maaf", "mf", "tolong", "mohon", "sukses",
    "berkah", "lancar", "amanah", "ramah", "salam", "semoga", "mudah", "mudahan",
    "syukur", "alhamdulillah", "allhamdulilah", "puji", "tuhan", "bismillah",
    "bintang", "star", "ulas", "ulasan", "review", "rating", "nilai", "respon", "respons",
    
    # 5. Promo, Bonus, & Giveaway
    "promo", "promosi", "diskon", "voucher", "cashback", "bonus", "bonusnya",
    "hadiah", "hadiahnya", "free", "freenya", "gratis", "gift", "koin", "klaim",
    
    # 6. Partikel Bahasa Sehari-hari & Pengisi Kalimat
    "nih", "sih", "tuh", "deh", "dong", "kok", "loh", "lah", "kan", "ya",
    "yah", "nya", "pun", "mah", "yuk", "eh", "oh", "ah", "wah", "haha",
    "hehe", "wkwk", "wkwkwk", "hihi", "gini", "gitu", "begitu", "begini",
    "pula", "aja", "saja", "kali", "cuma", "hanya", "terus", "makin",
    "lah", "dah", "tuh", "dong", "min", "say", "sayang", "next"
}

# Gabungan seluruh stopwords (Standar + Domain)
ALL_STOPWORDS = STANDARD_INDONESIAN_STOPWORDS.union(ECOMMERCE_DOMAIN_STOPWORDS)

def get_ecommerce_stopwords() -> set:
    """Mengembalikan set gabungan stopwords standar dan domain e-commerce."""
    return set(ALL_STOPWORDS)

def get_domain_only_stopwords() -> set:
    """Mengembalikan set kata henti yang khusus ditambahkan untuk domain e-commerce."""
    return set(ECOMMERCE_DOMAIN_STOPWORDS)
