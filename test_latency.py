import os
import sys
from foundry_local_sdk import FoundryLocalManager, Configuration
from main import answer_query

def main():
    print("====================================================")
    print(" 5. Hafta - Adım 2: Performans Ölçümü & Optimizasyon ")
    print("====================================================")

    config = Configuration(app_name="LocalRAGAssistant")
    try:
        mgr = FoundryLocalManager.instance
        if mgr is None:
            FoundryLocalManager.initialize(config)
            mgr = FoundryLocalManager.instance
    except Exception:
        FoundryLocalManager.initialize(config)
        mgr = FoundryLocalManager.instance

    test_question = "Mavi ışık 102 hatası aldığımda ne yapmalıyım?"

    print("\n[Senaryo A] Soğuk Çalıştırma (Cold Start) - Her adımda model bellekten silinir:")
    print("----------------------------------------------------------------------")
    # unload_model=True: Her seferinde model diskten RAM'e yüklenir ve silinir.
    answer_query(mgr, test_question, unload_model=True)

    print("\n[Senaryo B] Sıcak Çalıştırma (Hot Start) - Model bellekte tutulur:")
    print("----------------------------------------------------------------------")
    # unload_model=False: İlk çağrıda modeli yükler ve bellekte bırakır.
    print("[1. Soru - Belleğe Yükleme Yapılıyor...]")
    answer_query(mgr, test_question, unload_model=False)
    
    print("\n[2. Soru - Bellek Zaten Sıcak, Yanıt Anında Gelecek...]")
    answer_query(mgr, test_question, unload_model=False)

    # Test bittiği için en sonunda modeli bellekten boşaltıyoruz
    chat_alias = "qwen2.5-1.5b"
    chat_model = mgr.catalog.get_model(chat_alias)
    if chat_model.is_loaded:
        chat_model.unload()
        print("\n[*] Test tamamlandı. Bellek boşaltıldı.")

if __name__ == "__main__":
    main()
