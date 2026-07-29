# ⚡ Lumina-X: Yerel ve Çevrimdışı RAG Soru-Cevap Asistanı

Bu proje, Microsoft **Foundry Local SDK** ve **RAG** (Retrieval-Augmented Generation) mimarisi kullanılarak sıfır internet bağımlılığıyla çalışan, tamamen yerel (offline) ve yüksek doğruluklu bir Soru-Cevap (Q&A) asistanıdır.

Proje, akademik makaleler (ArXiv Metadata) üzerinde bilimsel araştırma asistanlığı yapabilecek şekilde yapılandırılmıştır.

---

## 🎯 Projenin Amacı

İnternet bağlantısının olmadığı veya veri gizliliğinin kritik önem taşıdığı senaryolarda; yerel dökümanları anlamsal (semantic) olarak indeksleyen, arama yapan ve tamamen yerel bir dil modeli (LLM) kullanarak kullanıcı sorularına güvenilir, halüsinasyonsuz ve atıflı yanıtlar üreten bir asistan geliştirmektir.

---

## 🏗️ Sistem Mimarisi (RAG Flow)

Sistemimiz uçtan uca tamamen yerel çalışan 4 temel katmandan oluşmaktadır:

```mermaid
graph TD
    A[ArXiv JSON Veri Seti] -->|sample_arxiv.py| B[data/arxiv_sample.txt]
    B -->|ingest.py - Paragraf Chunking| C[Metin Parçaları]
    C -->|qwen3-embedding-0.6b - 10'lu Batch| D[Vektör Temsilleri]
    D -->|SQLite SQL Yazımı| E[(local_rag.db)]
    F[Kullanıcı Sorusu] -->|Vektörleştirme| G[Sorgu Vektörü]
    G -->|SQLite Arama & Kosinüs Benzerliği| H[Sıralı Parçalar]
    H -->|Threshold 0.45 + Pruning %90| I[Seçkin Bağlam]
    I -->|Prompt Engineering & Phi-3.5-mini| J[Türkçe & Atıflı Cevap]
```

### 1. Bilgi Hazırlığı ve İndeksleme (Ingestion Pipeline)
*   **Veri Seti:** 5.42 GB'lık devasa `arxiv-metadata-oai-snapshot.json` veri setinden bellek dostu bir streaming yöntemi ile ilk 250 makale örneklenir.
*   **Parçalama (Chunking):** Her makale, başlık, yazar ve özet bütünlüğünü koruyacak şekilde paragraflara bölünür.
*   **Vektörleştirme (Embedding):** Yerel `qwen3-embedding-0.6b` modeli kullanılarak metinler vektörleştirilir. Zaman aşımı ve RAM limitlerini aşmamak için **10'lu mini-batch** (paketler) halinde işlenir.
*   **Depolama (SQLite Vector Storage):** Metinler, metaveriler ve vektörler (JSON formatında) `local_rag.db` SQLite tablosunda saklanır.

### 2. Arama ve Getirme (Retrieval & Filtering)
*   **Benzerlik Hesabı:** Kullanıcı sorusu ile veri tabanındaki makaleler arasında **Kosinüs Benzerliği** (Cosine Similarity) hesaplanır.
*   **Alt Eşik Değeri (Cosine Threshold = 0.45):** Benzerlik puanı `0.45` değerinin altında kalan tüm alakasız makaleler elenir. Eğer hiçbir parça bu eşiği aşamazsa, LLM tetiklenmeden doğrudan standart hata mesajı dönülür.
*   **Göreceli Bağlam Budama (Context Pruning = 0.90):** En yakın eşleşmenin benzerlik puanının `%90`'ı kadar yakın olmayan tüm ikincil parçalar elenerek bağlam gürültüsü engellenir.

### 3. Yanıt Üretimi (Generation)
*   **Dil Modeli:** Yerel `phi-3.5-mini` (3.8B Chat) modeli kullanılır.
*   **Sistem İstemi (Prompt Engineering):** Modele sadece bağlamdaki bilgilere sadık kalması, dış bilgisini kullanmaması ve kaynak göstermesi yönünde katı kurallar uygulanır.
*   **Son İşlem Güvenlik Duvarı (Post-processing):** Çıktı üzerinde regex ve kelime filtreleri uygulanarak halüsinasyon sızıntıları engellenir.

---

## 🚀 Kurulum ve Yerel Çalıştırma

### 1. Ön Gereksinimler
Sisteminizde Python 3.10 veya üzeri bir sürüm kurulu olmalıdır.

### 2. Bağımlılıkların Yüklenmesi
```bash
pip install -r requirements.txt
```

### 3. Veri Setinin Örneklenmesi
Öncelikle `archive/arxiv-metadata-oai-snapshot.json` konumundaki veri setinden 250 makalelik test örneklemini oluşturun:
```bash
python -X utf8 sample_arxiv.py
```

### 4. Verilerin İndekslemesi (Ingestion)
Oluşturulan örneklemi bölüp, vektörleştirerek SQLite veritabanına kaydetmek için:
```bash
python -X utf8 ingest.py
```

### 5. Web Arayüzünün Başlatılması (Streamlit UI)
Kullanıcı dostu, premium ve koyu temalı web arayüzünü çalıştırmak için:
```bash
streamlit run app.py
```

### 6. Otomatik Test Paketinin Çalıştırılması
Sistemin negatif ve pozitif senaryolarını test etmek için:
```bash
python -X utf8 test_suite.py
```

---

## 📊 Performans ve Hız Optimizasyonları

İşlemci (CPU) tabanlı çalıştırmalarda yerel çıkarım sürelerini en aza indirmek için şu tasarım kararları uygulanmıştır:

*   **Önbellek Koruma (Hot Caching):** Streamlit üzerinde `unload_model=False` kullanılarak modelin her sorudan sonra RAM'den silinmesi engellenmiş, model yükleme süresi **8.5 saniyeden 2.2 milisaniyeye** indirilmiştir.
*   **Kelime Sınırlandırması (Max Tokens = 100):** Üretilen yanıt uzunluğu sınırlandırılarak CPU üzerindeki çıkarım süresi **~42 saniyeden 23 saniye bandına** düşürülmüştür.
*   **LLM Atlama (0 ms Gecikme):** Eşik değerinin altındaki kapsam dışı sorularda LLM hiç çağrılmayarak sıfır işlemci yükü ve anında yanıt sağlanmıştır.

---

## ⚠️ Sistem Sınırları (Limitations)

*   **CPU Bağımlılığı:** Yerel ekran kartı (GPU) desteği olmayan donanımlarda yanıt süreleri 20-30 saniye arasındadır.
*   **Büyük Veri İndeksleme:** SQLite üzerinde k-d tree veya HNSW indeksleme bulunmadığı için yüzbinlerce makalelik veri setlerinde anlamsal arama yavaşlayabilir.
*   **Model Kapasitesi:** `phi-3.5-mini` (3.8B) mükemmel doğruluk sunmasına rağmen, 7B veya daha büyük bulut modellerine kıyasla daha dar bir mantıksal kapasiteye sahiptir.

---

## 📚 Kaynaklar ve Referanslar

*   [Microsoft Azure AI Foundry Local SDK](https://learn.microsoft.com/en-us/azure/ai-studio/)
*   [Retrieval-Augmented Generation (RAG) Design Patterns](https://learn.microsoft.com/en-us/azure/architecture/guide/nlp/retrieval-augmented-generation)
*   [Cosine Similarity in Vector Search Principles](https://learn.microsoft.com/en-us/azure/search/vector-search-overview)
