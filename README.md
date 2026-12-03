# UAS_PraktikumPI

## Anggota Kelompok

LINK GITHUB : https://github.com/firaamdhni/UAS_PraktikumPI

| Nama | 
|---|
| Syifa Salsabila |
| Fira Ramadhani | 
| Naila Hafizha | 
| Annisa Haura Dhiya | 
    
## Korpus

- Sumber: halaman produk Lazada Indonesia (`www.lazada.co.id`)
- **515 dokumen** (satu dokumen = satu produk) dengan 515 URL berbeda
- **1.955 ulasan**
- Isi dokumen: nama produk, kategori, URL, dan teks ulasan

| Kategori produk | Dokumen |
|---|---|
| Tas | 50 |
| Jaket wanita | 50 |
| Sepatu wanita | 50 |
| Kemeja wanita | 50 |
| Rok | 50 |
| Topi | 50 |
| Skincare | 50 |
| Pembersih wajah | 50 |
| Pelembap wajah | 50 |
| Serum wajah | 50 |
| Sweater wanita Korean style | 15 |

**Cara crawling:** [ISI: tool, langkah, dan nama file crawler]

**Pemeriksaan duplikat (>95%):** [ISI: metode, hasil, dan lokasi file bukti]

## Arsitektur

```
Crawling → korpus mentah → custom preprocessing → korpus bersih
                                                      │
                        Elasticsearch ◄───────────────┘
                        ├── review_custom   (BM25, LM Dirichlet)
                        └── review_standard (baseline BM25, StandardAnalyzer)
                                                      │
query → preprocessing yang sama → pencarian → (query expansion / Rocchio) → hasil
```

## Struktur Folder

```
.
├── README.md
├── requirements.txt
├── Indexing_Retrieval_QueryExpansion_Rocchio_Eval.ipynb   # indexing, retrieval, QE, Rocchio, evaluasi
├── preprocessing/                                         # custom analyzer
│   ├── __init__.py
│   ├── custom_analyzer.py
│   ├── slang_dict.py
│   ├── stopwords_domain.py
│   └── lucene_analyzer_adapter.py
├── hasil_review_preprocessed.json                         # korpus bersih
├── penilaian_terisi.csv                                   # relevance judgment manual
└── [ISI: korpus mentah, crawler, bukti duplikat, antarmuka, hasil evaluasi]
```

## Dependencies

- Python 3
- Elasticsearch **8.19.9** (diunduh otomatis oleh notebook)
- Library Python di `requirements.txt`:

```
requests
pandas
PySastrawi==1.2.1
matplotlib
```

> Pakai paket **`PySastrawi`**, bukan paket `Sastrawi`. Keduanya diimpor dengan nama `Sastrawi`, tetapi hasil preprocessing dengan paket `Sastrawi` tidak sama dengan korpus bersih. Bila telanjur terpasang: `pip uninstall -y Sastrawi PySastrawi`, lalu `pip install PySastrawi==1.2.1`.

## Instalasi dan Menjalankan Elasticsearch

Elasticsearch tidak perlu dipasang manual dan tidak memerlukan Docker. Sel awal notebook mengunduhnya (ratusan MB), mengatur mode satu node tanpa password, lalu menjalankannya di `http://localhost:9200`.

### Google Colab

1. Buka notebook di Google Colab.
2. Kompres folder `preprocessing` menjadi `preprocessing.zip`.
3. Di panel **Files**, upload `hasil_review_preprocessed.json`, `preprocessing.zip`, dan `penilaian_terisi.csv`.
4. Pilih **Runtime → Run all**.
5. Pastikan muncul `Elasticsearch 8.19.9 aktif` dan `Konsistensi preprocessing: 515/515 dokumen identik`.

### VS Code di Windows 

1. Pasang Python serta ekstensi Python dan Jupyter.
2. Jalankan `pip install -r requirements.txt`.
3. Taruh notebook, file JSON, `penilaian_terisi.csv`, dan folder `preprocessing` dalam satu folder.
4. Buka notebook, pilih kernel Python, lalu **Run All**. Elasticsearch disimpan di folder `es-uas` pada home pengguna.

Bila Elasticsearch gagal menyala, lihat file `es.log`. Indeks dibuat ulang setiap sel indexing dijalankan.

## Menjalankan Search Engine

### Antarmuka

[ISI: framework, perintah menjalankan, dan tangkapan layar]

### Lewat notebook

Setelah semua sel dijalankan:

```python
terms, hits = search("tas ransel tahan air", "bm25", k=10)   # "bm25", "lmd", atau "baseline"
pd.DataFrame(hits, columns=["rank", "skor", "id", "judul", "url"])

# dengan query expansion
bobot = ekspansi_query("rok kasual")[1]
total, hits = cari_berbobot(bobot, "bm25", k=10)             # "bm25" atau "lmd"
```

## Custom Preprocessing

Pipeline yang sama dipakai untuk dokumen dan query:

1. **Cleaning:** HTML, URL, emoji, simbol rating, emoticon, huruf berulang (3 kali atau lebih menjadi satu), tanda baca
2. **Case folding**
3. **Tokenisasi:** hanya token huruf dengan panjang minimal 2
4. **Normalisasi slang** dengan kamus belanja online
5. **Stopword removal:** daftar Sastrawi ditambah stopword domain e-commerce
6. **Stemming** Sastrawi, lalu penyaringan stopword sekali lagi

| Sebelum | Sesudah |
|---|---|
| pertahanin terus ya kualitas produk-nya,jgn kek brand sebelah(makin kesini makin jelek tp makin mahal)🤭🤭😁😁🙏🙏 | tahan kualitas produk brand belah kesini jelek mahal |
| pembersih wajah untuk kulit berjerawat | bersih wajah kulit jerawat |
| tas ori gak gampang rusak | tas asli rusak |

Token hasil preprocessing diindeks dengan `WhitespaceAnalyzer`.

## Indexing dan Model Retrieval

| Indeks | Teks | Analyzer | Dokumen | Total token | Term unik | Rata-rata panjang |
|---|---|---|---|---|---|---|
| `review_custom` | token hasil preprocessing | whitespace | 515 | 22.748 | 2.928 | 44,17 |
| `review_standard` | nama produk + kategori + ulasan mentah | standard | 515 | 37.005 | 4.472 | 71,85 |

**BM25** (k1 = 1,2; b = 0,75):

$$score(q,D)=\sum_{t\in q}\ln\left(1+\frac{N-df+0.5}{df+0.5}\right)\cdot\frac{(k_1+1)\cdot tf}{tf+k_1\left(1-b+b\frac{|D|}{avgdl}\right)}$$

**LM Dirichlet** (μ = 100):

$$score(q,D)=\sum_{t\in q\cap D}\max\left(0,\ \ln\left(1+\frac{tf}{\mu P(t|C)}\right)+\ln\frac{\mu}{|D|+\mu}\right),\quad P(t|C)=\frac{cf+1}{|C|+1}$$

Nilai μ = 100 dipilih karena dokumen pendek; nilai ini belum dioptimasi.

Hitungan manual untuk term `jerawat` pada dokumen `lzd_serum_005` sama dengan skor Elasticsearch: BM25 3,886497 dan LM Dirichlet 2,351251. Posting list beberapa term (`tas`, `jerawat`, `bersih`, `nyaman`, `murah`) ditampilkan di notebook.

## Query Expansion dan Relevance Feedback

- **Kamus sinonim mandiri:** 23 pasangan, berlaku dua arah
- **Query expansion:** term asli berbobot 1, sinonim berbobot 0,5
- **Rocchio:** α = 1, β = 0,75, γ = 0,15, dengan 10 term tambahan; vektor dokumen diambil dari term vector indeks

## Contoh Query dan Hasil

### Query: `tas ransel tahan air` (5 teratas)

| Peringkat | BM25 | Skor | LM Dirichlet | Skor | Baseline | Skor |
|---|---|---|---|---|---|---|
| 1 | lzd_tas_002 | 12,380 | lzd_tas_032 | 6,079 | lzd_tas_032 | 12,770 |
| 2 | lzd_tas_001 | 12,356 | lzd_tas_002 | 5,768 | lzd_tas_002 | 12,467 |
| 3 | lzd_tas_004 | 12,203 | lzd_tas_004 | 5,596 | lzd_tas_035 | 12,370 |
| 4 | lzd_tas_032 | 11,726 | lzd_tas_039 | 5,472 | lzd_tas_039 | 12,125 |
| 5 | lzd_tas_006 | 11,459 | lzd_tas_001 | 5,064 | lzd_tas_004 | 12,061 |

Skor antar model memiliki skala berbeda, jadi tidak dibandingkan langsung.

| ID | Nama produk (dipotong) |
|---|---|
| lzd_tas_002 | Promo Tas Ransel Polo Milano 88372 |
| lzd_tas_001 | Tas Ransel Kalibre Backpack |
| lzd_tas_004 | Promo Tas Ransel Polo Milano 88372 |
| lzd_tas_032 | PURAAMA - Tas Serut Gendong Anti Air |
| lzd_tas_006 | WEIXIER B709 Tas Punggung Pria Ransel Laptop Backpack Anti Air |

### Query expansion

| Query | Term sesudah expansion | Dokumen cocok |
|---|---|---|
| sepatu empuk dipakai | sepatu, empuk, pakai, sneakers (0,5), nyaman (0,5) | 161 → 215 |
| rok kasual | rok, kasual, skirt (0,5) | 89 → 89 (urutan berubah) |
| kulit berjerawat | kulit, jerawat, acne (0,5) | 153 → 161 |

### Relevance feedback

Pada query `tas ransel tahan air`, rata-rata peringkat dokumen yang dinilai relevan berubah dari 3,83 menjadi 3,50 dan dokumen tidak relevan dari 8,00 menjadi 11,00. Dokumen umpan balik cenderung ikut naik, sehingga angka ini bukan bukti peningkatan kualitas.

## Evaluasi

- **12 query uji**, relevance judgment manual 0/1
- **Pooling:** 20 hasil teratas dari tiap konfigurasi, 298 pasangan query-dokumen dinilai
- Semua konfigurasi memakai korpus, query, dan penilaian yang sama

Query uji: tas ransel tahan air; tas selempang pria; jaket wanita bahannya tebal; sepatu yang nyaman dipakai; kemeja wanita bahan adem; rok plisket; topi baseball pria; sweater wanita rajut; pembersih wajah untuk kulit berjerawat; pelembab untuk kulit kering; serum yang mencerahkan kulit; skincare untuk memudarkan bekas jerawat.

<!-- Bila penilaian diperbaiki, jalankan ulang bagian E lalu perbarui tabel dan kalimat di bawah. -->

| Konfigurasi | P@10 | Recall@10 | F1@10 | MAP |
|---|---|---|---|---|
| **BM25 (custom)** | **0,8167** | **0,5799** | **0,6425** | **0,8049** |
| LM Dirichlet (custom) | 0,7917 | 0,5592 | 0,6202 | 0,7618 |
| Baseline BM25 | 0,8000 | 0,5532 | 0,6193 | 0,7701 |

BM25 dengan custom preprocessing memperoleh nilai rata-rata tertinggi pada keempat metrik. Selisihnya kecil (MAP 0,035 di atas baseline dan 0,043 di atas LM Dirichlet) dan tidak berlaku pada semua query.

## Keterbatasan

- Negasi hilang: `gak` dinormalisasi menjadi `tidak`, lalu dibuang sebagai stopword.
- Kata `pengiriman` dan `seller` terbuang oleh stopword, sehingga tidak bisa dicari di indeks custom.
- Kamus sinonim disusun manual dan hanya mencakup 23 pasangan; term hasil Rocchio dapat menyebabkan query drift.
- Recall dihitung terhadap dokumen relevan di dalam pool, dan MAP dihitung sampai peringkat 20.
- Setiap query dinilai satu orang, sehingga kesepakatan antarpenilai tidak diukur.
- Hanya 12 query pada korpus kecil; uji signifikansi tidak dilakukan.
