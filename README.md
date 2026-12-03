# UAS_PraktikumPI
# Search Engine Review Produk E-commerce

UAS Praktikum Penelusuran Informasi, kategori **8. Review Produk E-commerce**.

Mesin pencari produk berdasarkan halaman ulasan, memakai custom preprocessing Bahasa Indonesia dan Elasticsearch (berbasis Apache Lucene). Dua model retrieval, **BM25** dan **LM Dirichlet**, dibandingkan dengan baseline **BM25 + StandardAnalyzer**. Tersedia juga query expansion dengan kamus sinonim dan relevance feedback Rocchio.

LINK GITHUB : https://github.com/firaamdhni/UAS_PraktikumPI

## Anggota Kelompok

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


## Dependencies

- Python 3
- Elasticsearch **8.19.9** (diunduh otomatis oleh notebook, atau dipasang manual untuk menjalankan antarmuka secara lokal)
- Library Python di `requirements.txt`:

```
requests
pandas
PySastrawi==1.2.1
matplotlib
starlette
uvicorn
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

Antarmuka berupa aplikasi web (Starlette + Uvicorn) yang memakai `search_engine.py`. Node.js tidak diperlukan.

### 1. Siapkan folder proyek
Semua file berikut harus berada dalam satu folder:

```
app.py, search_engine.py, requirements.txt
hasil_review_preprocessed.json
preprocessing/            (berisi __init__.py, custom_analyzer.py, slang_dict.py, stopwords_domain.py, lucene_analyzer_adapter.py)
static/                   (berisi index.html, lab.html, app.js, lab.js, styles.css, lab.css)
qrels.csv, evaluasi_per_query.csv, evaluasi_ringkasan.csv, evaluasi_perbandingan.png   (untuk halaman Evaluasi)
```

### 2. Pasang library
```
python -m venv .venv
.venv\Scripts\activate          # Windows; Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Nyalakan Elasticsearch 8.19.9
Indeks tersimpan di dalam Elasticsearch, bukan di file proyek.

1. Unduh dan ekstrak Elasticsearch **8.19.9** dari https://www.elastic.co/downloads/elasticsearch. Docker tidak diperlukan.
2. Tambahkan dua baris ini di `config/elasticsearch.yml` (kode memanggil Elasticsearch tanpa password):
   ```
   xpack.security.enabled: false
   discovery.type: single-node
   ```
3. Jalankan `bin\elasticsearch.bat` (Windows) atau `bin/elasticsearch` (Linux/Mac). Buka `http://localhost:9200`; harus muncul JSON versi 8.19.9.
4. Buat indeks sekali saja:
   ```python
   python -c "from search_engine import SearchEngine; print(SearchEngine().index_to_elasticsearch())"
   ```
   Cek `http://localhost:9200/_cat/indices?v`: harus ada `review_custom` dan `review_standard`, masing-masing 515 dokumen.

Bila Elasticsearch tidak menyala atau indeks belum dibuat, aplikasi otomatis memakai mesin Python bawaan dengan rumus yang sama. Angkanya bisa sedikit berbeda dari notebook.

### 4. Jalankan aplikasi
```
python app.py
```
Browser terbuka otomatis di **http://127.0.0.1:8000**. Opsi: `--port 8080` untuk mengganti port, `--no-browser` agar browser tidak terbuka. Hentikan dengan `Ctrl+C`.

Untuk demo, pastikan pil di kanan atas halaman pencarian bertuliskan **Backend: Elasticsearch**.

### Halaman dan fitur

| Halaman | Isi |
|---|---|
| `/` (juga `/lab`), tab **Pencarian** | Input query, pilihan metode (BM25, LM Dirichlet, Baseline, Bandingkan 3 model), tombol Cari, skor, judul, potongan ulasan, tautan sumber, highlight kata, perluasan dengan sinonim, filter kategori, jumlah hasil, riwayat pencarian, contoh query, relevance feedback Rocchio |
| `/` (tab **Evaluasi**) | Grafik dan tabel perbandingan (P@10, Recall@10, F1@10, MAP), serta evaluasi ulang langsung |
| `/katalog` | Katalog produk bergaya toko online tanpa skor, dengan pengurutan harga dan diskon |

### Contoh pemakaian dari Python
```python
from search_engine import SearchEngine

mesin = SearchEngine()
hasil = mesin.search("tas ransel tahan air", config="bm25", k=5)   # "bm25", "lmd", atau "baseline"
print(hasil["backend_used"])                                       # "elasticsearch" atau "python"
for h in hasil["hits"]:
    print(h["rank"], h["skor"], h["id"], h["judul"][:60])
```

### Jika bermasalah
- `ModuleNotFoundError`: library belum terpasang, atau interpreter yang aktif bukan `.venv`.
- `FileNotFoundError: Dataset tidak ditemukan`: `hasil_review_preprocessed.json` tidak berada di folder yang sama dengan `app.py`.
- `ImportError` pada `preprocessing`: pastikan `preprocessing/__init__.py` ada langsung di dalam folder `preprocessing`.
- Halaman terbuka, tetapi pil bertuliskan backend Python: Elasticsearch belum menyala atau indeks belum dibuat (langkah 3).
- Port 8000 terpakai: jalankan `python app.py --port 8080`.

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


| Konfigurasi | P@10 | Recall@10 | F1@10 | MAP |
|---|---|---|---|---|
| **BM25 (custom)** | **0,8167** | **0,5799** | **0,6425** | **0,8049** |
| LM Dirichlet (custom) | 0,7917 | 0,5592 | 0,6202 | 0,7618 |
| Baseline BM25 | 0,8000 | 0,5532 | 0,6193 | 0,7701 |

BM25 dengan custom preprocessing memperoleh nilai rata-rata tertinggi pada keempat metrik. Selisihnya kecil (MAP 0,035 di atas baseline dan 0,043 di atas LM Dirichlet) dan tidak berlaku pada semua query.
