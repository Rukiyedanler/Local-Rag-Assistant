# ⚡ Lumina-X: Yerel ve Çevrimdışı RAG Soru-Cevap Asistanı

Bu proje, Microsoft **Foundry Local SDK** ve **RAG** (Retrieval-Augmented Generation) mimarisi kullanılarak sıfır internet bağımlılığıyla çalışan, tamamen yerel (offline) ve yüksek doğruluklu bir akademik Soru-Cevap (Q&A) asistanıdır. 

Proje, 3 milyondan fazla makale içeren devasa **ArXiv Akademik Veri Kümesi** üzerinde, yerel işlemci (CPU) donanımıyla çalışabilecek şekilde optimize edilmiş uçtan uca bir anlamsal arama ve cevap sentezleme sistemidir.

---

## 🏗️ Proje Dosya Yapısı ve Görevleri

```text
├── archive/
│   └── arxiv-metadata-oai-snapshot.json   # 5.42 GB ham ArXiv JSON veri kümesi (Git dışı)
├── data/
│   └── arxiv_sample.txt                   # sample_arxiv.py ile oluşturulmuş 250 makalelik test seti
├── app.py                                 # Streamlit ile yazılmış premium, koyu tema web arayüzü
├── main.py                                # Vektör arama, bağlam budama ve yerel LLM entegrasyonu (Ana Mantık)
├── ingest.py                              # Paragraf bazlı bölme, batch embedding ve SQLite depolama boru hattı
├── chunker.py                             # Belgeleri anlamlı paragraflara ayıran temizlik modülü
├── sample_arxiv.py                        # Devasa JSON dosyasını bellek dostu işleyen örnekleyici modül
├── test_suite.py                          # 8 senaryoluk otomatik fonksiyonel test otomasyon paketi
├── test_latency.py                        # Cold start / Hot cache performans analiz profilcisi
├── requirements.txt                       # Gerekli kütüphaneler (Foundry Local SDK, Streamlit, vb.)
└── .gitignore                             # Dev veri kümesini ve veri tabanlarını filtreleyen yapılandırma
```

---

## 🎯 Projenin Temel Özellikleri & Mühendislik Kararları

### 1. Kesin Halüsinasyon Koruması (Anti-Hallucination Guardrails)
*   **Benzerlik Eşiği (Cosine Threshold = 0.45):** Geri getirme aşamasında sorgu ile doküman arasındaki kosinüs benzerlik skoru `0.45` değerinin altındaysa, LLM hiç çağrılmaz. Bu sayede, kapsam dışı ve sohbet sorularına anında ve sıfır donanım maliyetiyle `"Üzgünüm, sağlanan belgelerde..."` yanıtı verilir.
*   **Göreceli Bağlam Budama (Context Pruning = 0.90):** Arama sonuçlarında en yüksek puana sahip makalenin kosinüs skorunun en az `%90`'ına sahip olmayan diğer tüm makaleler ("gürültülü bağlamlar") elenir. Bu, modelin alakasız makaleleri karıştırmasını engeller.
*   **Post-processing Güvenlik Duvarı:** Modelin cevabı sentezledikten sonra negatif veya kaçamak ifadeler kullanması durumunda, yanıt kod seviyesinde standartlaştırılır.

### 2. İşlemci (CPU) Optimizasyonları
*   **Model Bellek Önbellekleme (Hot Caching):** Web sunucusunda modelin her istekten sonra bellekten kaldırılmasını (`unload_model=False`) engelleyerek disk yükleme süresi **8.5 saniyeden 2.2 milisaniyeye** düşürülmüştür.
*   **Token Sınırı (max_tokens = 100):** Üretilen yanıt uzunluğu sınırlandırılarak CPU üzerindeki çıkarım süresi **~42 saniyeden 23-29 saniye bandına** (yaklaşık 2 kat) düşürülmüştür.
*   **Paketli Embedding İşleme (Batch Size = 10):** CPU üzerinde toplu vektörleştirme yapılırken bellek şişmesini ve zaman aşımlarını engellemek için metinler 10'arlı paketler halinde embedding modeline gönderilir.

---

## 🏗️ Sistem Mimarisi ve Veri Akışı

Sistemimiz uçtan uca tamamen yerel çalışan 4 temel katmandan oluşmaktadır:

```mermaid
graph TD
    A[ArXiv JSON Veri Seti 5.4GB] -->|sample_arxiv.py| B[data/arxiv_sample.txt]
    B -->|ingest.py - Paragraf Bölme| C[Metin Parçaları]
    C -->|qwen3-embedding-0.6b - 10'lu Batch| D[Vektör Temsilleri]
    D -->|SQLite SQL Yazımı| E[(local_rag.db)]
    F[Kullanıcı Sorusu] -->|Vektörleştirme| G[Sorgu Vektörü]
    G -->|SQLite Arama & Kosinüs Benzerliği| H[Sıralı Parçalar]
    H -->|Threshold 0.45 + Pruning %90| I[Seçkin Bağlam]
    I -->|Prompt Engineering & Phi-3.5-mini| J[Türkçe & Atıflı Cevap]
```

---

## 📊 Performans Değerlendirme Raporu (Benchmarks)

Yerel donanımımız üzerinde yapılan zaman analizi testlerinde elde edilen sonuçlar:

| İşlem Adımı | Soğuk Çalıştırma (Cold Start) | Sıcak Çalıştırma (Hot Cache) | Hızlanma Oranı |
| :--- | :--- | :--- | :--- |
| **Arama & Benzerlik Analizi** | ~3.4 saniye | ~2.6 saniye | ~1.3x |
| **Modelin RAM'e Yüklenmesi** | **~8.5 saniye** | **0.0 ms** | **Sonsuz** |
| **LLM Yanıt Üretimi (Inference)** | ~41.8 saniye | ~23.2 saniye | ~1.8x |
| **Toplam Süre** | **53.7 saniye** | **25.8 saniye** | **2.1x Toplam Hızlanma** |

---

## 🛠️ Temel Kod Blokları Derin Bakış

### 1. Kosinüs Benzerliği ve Göreceli Bağlam Budama (`main.py`)
Geri getirilen parçaların kalitesini optimize eden arama mantığımız:

```python
# Benzerlik eşik değerinin altındaki parçaları eliyoruz (Halüsinasyon koruması)
filtered_ranked = [c for c in ranked if c["score"] >= threshold]

if not filtered_ranked:
    return []
    
# Göreceli Eşik Değeri Filtresi (Context Pruning):
# En yüksek skora sahip parçayı koruruz. Diğer parçaları ise, eğer en yüksek skorun
# en az %90'ı kadar yakınlığa sahiplerse bağlama ekleriz. Bu, gürültülü bağlamı temizler.
top_score = filtered_ranked[0]["score"]
pruned_ranked = [c for c in filtered_ranked if c["score"] >= (top_score * 0.9)]
```

### 2. Güvenli Batch Ingestion (`ingest.py`)
Büyük dosyaları yerel işlemci sınırlarını zorlamadan indeksleme mantığımız:

```python
# Metin Parçalarını Paketler Halinde Vektörleştirme (Batching)
batch_size = 10
total_chunks = len(all_chunks)

for i in range(0, total_chunks, batch_size):
    batch = all_chunks[i : i + batch_size]
    batch_texts = [chunk["text"] for chunk in batch]
    res = embedding_client.generate_embeddings(batch_texts)
    for idx, item in enumerate(res.data):
        batch[idx]["embedding"] = item.embedding
```

---

## 🚀 Kurulum ve Yerel Çalıştırma Talimatları

### 1. Geliştirme Ortamı Kurulumu
Gerekli kütüphaneleri yüklemek için terminalde çalıştırın:
```bash
pip install -r requirements.txt
```

### 2. ArXiv Veri Setinin Örneklenmesi
`archive/arxiv-metadata-oai-snapshot.json` veri setinden 250 makalelik test örneklemini oluşturun:
```bash
python -X utf8 sample_arxiv.py
```

### 3. Vektör Depolama ve SQLite İndeksleme (Ingestion)
Metinleri paragraflara ayırıp, embedding'lerini hesaplayarak veri tabanına kaydetmek için:
```bash
python -X utf8 ingest.py
```

### 4. Streamlit Web UI Başlatma
Kullanıcı dostu, premium ve koyu temalı web arayüzünü çalıştırmak için:
```bash
streamlit run app.py
```

### 5. Otomatik Test Koşumu
Sistemin negatif ve pozitif senaryolarını doğrulamak için:
```bash
python -X utf8 test_suite.py
```

---

## ⚠️ Sistem Sınırları ve Gelecek Yol Haritası

### Mevcut Sınırlar:
*   **CPU Darboğazı:** Yerel GPU hızlandırması (CUDA/ROCm) olmadığında dil modeli üretim hızları token başına 100-200ms arasındadır.
*   **Vektör Arama Ölçeği:** SQLite tablosundaki doğrusal arama (exact search) 100.000 kayıttan sonra yavaşlayacaktır.

### Gelecek Yol Haritası (Roadmap):
*   **Llama.cpp & GGUF Desteği:** Phi-3.5-mini modelini 4-bit quantized (GGUF) olarak yerel çalıştırmak çıkarım sürelerini 3-4 saniye bandına indirecektir.
*   **HNSW İndeksi:** SQLite veritabanı yerine yerel çalışan `Faiss` veya `ChromaDB` entegrasyonu ile arama hızı mikro saniyelere düşürülecektir.
*   **Hibrit Arama (Hybrid Search):** BM25 anahtar kelime araması ile vektör aramasının birleştirilmesi (Reciprocal Rank Fusion - RRF) ile geri getirme doğruluğu %95 üzerine çıkarılacaktır.

---

## 📚 Referanslar ve Eğitim Kaynakları

*   [Microsoft Azure AI Foundry Local SDK Belgeleri](https://learn.microsoft.com/en-us/azure/ai-studio/)
*   [Retrieval-Augmented Generation (RAG) Mimarileri ve Tasarım Kalıpları](https://learn.microsoft.com/en-us/azure/architecture/guide/nlp/retrieval-augmented-generation)
*   [Vektör Arama Sistemlerinde Cosine Similarity Yaklaşımları](https://learn.microsoft.com/en-us/azure/search/vector-search-overview)
