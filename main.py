import json
import math
import os
import sqlite3
import sys
import time
from foundry_local_sdk import FoundryLocalManager, Configuration

# 1. Benzerlik Hesaplama (Kosinüs Benzerliği)
def cosine_similarity(vec_a, vec_b):
    dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot_product / (norm_a * norm_b)

# 2. Geri Getirme (Retrieval) Fonksiyonu
def get_top_chunks(mgr, query: str, top_k: int = 2, threshold: float = 0.45):
    """Sorguyu vektörleştirir ve SQLite'dan en yakın metinleri getirir (Eşik Değeri Korumalı)."""
    embed_alias = "qwen3-embedding-0.6b"
    
    # Embedding modelini yükleme
    model = mgr.catalog.get_model(embed_alias)
    if not model.is_loaded:
        model.load()
    
    # Sorgu vektörünü alma
    embedding_client = model.get_embedding_client()
    query_res = embedding_client.generate_embeddings([query])
    query_vector = query_res.data[0].embedding
    
    # Model belleğini boşaltma
    model.unload()

    # Veri tabanından dokümanları çekme
    db_name = "local_rag.db"
    if not os.path.exists(db_name):
        print(f"Hata: Veri tabanı bulunamadı ('{db_name}'). Lütfen önce 'ingest.py' betiğini çalıştırın.")
        sys.exit(1)
        
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute("SELECT content, source, chunk_id, embedding FROM documents;")
    rows = cursor.fetchall()
    conn.close()

    # Benzerlik skorlarını hesaplama
    ranked = []
    for content, source, chunk_id, raw_embedding in rows:
        doc_vector = json.loads(raw_embedding)
        score = cosine_similarity(query_vector, doc_vector)
        ranked.append({
            "score": score,
            "content": content,
            "source": source,
            "chunk_id": chunk_id
        })
        
    # Metin parçalarını benzerlik skoruna göre azalan sırayla sıralıyoruz
    ranked.sort(key=lambda x: x["score"], reverse=True)
    
    # Benzerlik eşik değerinin altındaki parçaları eliyoruz (Halüsinasyon koruması)
    filtered_ranked = [c for c in ranked if c["score"] >= threshold]
    
    if not filtered_ranked:
        return []
        
    # Göreceli Eşik Değeri Filtresi (Context Pruning):
    # En yüksek skora sahip parçayı koruruz. Diğer parçaları ise, eğer en yüksek skorun
    # en az %90'ı kadar yakınlığa sahiplerse bağlama ekleriz. Bu, gürültülü bağlamı temizler.
    top_score = filtered_ranked[0]["score"]
    pruned_ranked = [c for c in filtered_ranked if c["score"] >= (top_score * 0.9)]
    
    return pruned_ranked[:top_k]

# 3. İstem ve Cevap Üretim (Generation) Fonksiyonu
def answer_query(mgr, user_question: str, unload_model: bool = True) -> str:
    """Kullanıcı sorusuna karşılık en yakın metinleri bulur ve yerel LLM ile cevaplandırır (Zaman Analizli)."""
    start_time = time.time()
    
    # 1. Adım: Benzer doküman parçalarını (bağlam) bul
    print("[1/3] Veri tabanında ilgili bağlam aranıyor...")
    retrieval_start = time.time()
    top_chunks = get_top_chunks(mgr, user_question, top_k=1)
    retrieval_time = time.time() - retrieval_start
    
    if not top_chunks:
        total_time = time.time() - start_time
        print(f"\n--- Performans Metrikleri (LLM Çağrılmadı) ---")
        print(f"-> Arama & Geri Getirme: {retrieval_time * 1000:.1f} ms")
        print(f"-> Toplam Süre: {total_time:.3f} saniye")
        print("----------------------------------------------")
        return "Sorry, there is no information about this topic in the provided documents."

    # Bağlamı ve kaynakları oluşturma
    context_text = "\n\n".join([f"[{c['source']} - Parça {c['chunk_id']}]: {c['content']}" for c in top_chunks])
    
    # 2. Adım: Yerel LLM modelini yükleme (Yüksek doğruluk için phi-3.5-mini modelini seçiyor ve hızı max_tokens ile optimize ediyoruz)
    chat_alias = "phi-3.5-mini"
    print(f"[2/3] Yerel LLM '{chat_alias}' çıkarım için hazırlanıyor...")
    llm_load_start = time.time()
    
    chat_model = mgr.catalog.get_model(chat_alias)
    
    if not chat_model.is_cached:
        print(f"-> '{chat_alias}' yerel önbellekte bulunamadı. İndiriliyor (Yaklaşık 2.2 GB)...")
        print("Not: Bu işlem internet hızınıza bağlı olarak birkaç dakika sürebilir...")
        chat_model.download()
        print("Model indirme tamamlandı.")
        
    is_loading_required = not chat_model.is_loaded
    if is_loading_required:
        print("-> Model RAM'e yükleniyor...")
        chat_model.load()
    
    llm_load_time = time.time() - llm_load_start
        
    chat_client = chat_model.get_chat_client()
    chat_client.settings.max_tokens = 60
    chat_client.settings.temperature = 0.1
    chat_client.settings.top_p = 0.9

    # 3. Adım: Katı Sistem İstem Mühendisliği (Prompt Engineering)
    system_prompt = """You are an ArXiv Q&A assistant specializing in scientific publications and academic papers. Your task is to answer user questions in English, based ONLY on the provided CONTEXT text.

### INSTRUCTIONS:
1. Write a single-sentence answer (maximum 25 words). Keep it extremely brief and direct.
2. Answer the question using a meaningful English explanation sentence based on the provided <context> tags. Do not simply copy-paste raw parts of the context or output only the citation.
3. Do not repeat the question as an introduction, start directly with the answer.
4. Answer based only on the article information (Title, Abstract, etc.) inside the <context> tags. Do not use any outside knowledge or assumptions.
5. If the requested information is not present in the context, do not explain or write anything else, just reply with: "Sorry, there is no information about this topic in the provided documents."
6. If the information is in the context, provide a clear and concise answer and append the source at the end of your answer in this exact format: "[Source: file_name.txt - Chunk X]"
"""

    user_content = f"""<context>
{context_text}
</context>

KULLANICI SORUSU:
{user_question}"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]

    # 4. Adım: Çıkarım (Inference)
    # Yerel LLM modelini kullanarak bağlam destekli yanıt üretiyoruz
    print("[3/3] Yerel LLM ile cevap sentezleniyor...")
    llm_gen_start = time.time()
    try:
        response = chat_client.complete_chat(messages)
        answer = response.choices[0].message.content
        
        # Son İşlem (Post-processing) Güvenlik Duvarı:
        # Eğer model bilgi bulamadığını belirten anahtar kelimeleri içeriyorsa, yanıtı standartlaştırıyoruz.
        answer_lower = answer.lower()
        negative_keywords = ["no information", "sorry", "do not know", "don't know", "not mentioned", "not found", "üzgünüm", "bilgi bulunmamaktadır"]
        if any(kw in answer_lower for kw in negative_keywords) or len(answer.strip()) < 10:
            answer = "Sorry, there is no information about this topic in the provided documents."
            
    except Exception as e:
        answer = f"Çıkarım hatası: {e}"
    
    llm_gen_time = time.time() - llm_gen_start
    total_time = time.time() - start_time

    # Performans Raporlama
    print(f"\n--- Performans Metrikleri ---")
    print(f"-> Arama & Geri Getirme      : {retrieval_time * 1000:.1f} ms")
    if is_loading_required:
        print(f"-> LLM RAM'e Yükleme (Disk)  : {llm_load_time * 1000:.1f} ms (Yükleme Yapıldı)")
    else:
        print(f"-> LLM RAM'e Yükleme (Önbellek) : {llm_load_time * 1000:.1f} ms (Zaten Yüklü)")
    print(f"-> LLM Yanıt Üretimi (Inference): {llm_gen_time * 1000:.1f} ms")
    print(f"-> Toplam İşlem Süresi       : {total_time:.3f} saniye")
    print("--------------------------------")

    # Belleği boşaltma kararı
    if unload_model:
        chat_model.unload()
        print("[*] Donanım tasarrufu için LLM bellekten kaldırıldı.")
    else:
        print("[*] Performans artışı için LLM bellekte tutulmaya devam ediliyor.")
    
    return answer

def main():
    print("====================================================")
    print("   Lumina-X Yerel RAG Asistanı - Uçtan Uca Test     ")
    print("====================================================")

    # SDK Konfigürasyonu
    config = Configuration(app_name="LocalRAGAssistant")
    FoundryLocalManager.initialize(config)
    mgr = FoundryLocalManager.instance

    # Uçtan Uca RAG Testi (Akademik ArXiv modunda test sorusu)
    test_question = "What algorithm is used for sparsity-certifying graph decompositions?"
    print(f"Kullanıcı Sorusu: '{test_question}'\n")
    
    final_answer = answer_query(mgr, test_question)
    
    print("\n================== ASİSTAN YANITI ==================")
    print(final_answer)
    print("====================================================")

if __name__ == "__main__":
    main()
