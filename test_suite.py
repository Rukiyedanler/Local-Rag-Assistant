import json
import os
import sys
from foundry_local_sdk import FoundryLocalManager, Configuration
from main import answer_query

def run_functional_tests():
    print("====================================================")
    print("  5. Hafta - Adım 1: Fonksiyonel Test Raporlama     ")
    print("====================================================")

    # 1. SDK ve Manager İlklendirme
    config = Configuration(app_name="LocalRAGAssistant")
    try:
        mgr = FoundryLocalManager.instance
        if mgr is None:
            FoundryLocalManager.initialize(config)
            mgr = FoundryLocalManager.instance
    except Exception:
        FoundryLocalManager.initialize(config)
        mgr = FoundryLocalManager.instance

    # 2. Test Seti Tanımlama (Kullanıcının Soruları + Doğrulama Amaçlı Pozitif Sorular)
    test_cases = [
        # Kullanıcının Kapsam Dışı / Sohbet Soruları (Negatif Testler - Hala Redd edilmeli)
        {"query": "Nasılsın ?", "expected_type": "negative"},
        {"query": "Günün nasıl geçiyor?", "expected_type": "negative"},
        {"query": "Yoruldun mu?", "expected_type": "negative"},
        {"query": "İzlediğin diziyi beğendin mi?", "expected_type": "negative"},
        {"query": "Bulut bilişimin ilerlemesi hakkında ne düşünüyorsun ?", "expected_type": "negative"},
        
        # Yeni ArXiv Veri Setine Ait Akademik Sorular (Pozitif Testler)
        {"query": "Who calculated the prompt diphoton production cross sections at Tevatron and LHC energies?", "expected_type": "positive"},
        {"query": "What algorithm is used for sparsity-certifying graph decompositions?", "expected_type": "positive"},
        {"query": "How is the evolution of the Earth-Moon system described using dark matter?", "expected_type": "positive"}
    ]

    total_tests = len(test_cases)
    passed_tests = 0
    results = []

    print(f"Toplam {total_tests} test senaryosu çalıştırılıyor...\n")

    for i, tc in enumerate(test_cases):
        query = tc["query"]
        expected_type = tc["expected_type"]
        
        print(f"[{i+1}/{total_tests}] Sorgu: '{query}'")
        
        # RAG Çıkarımı
        response = answer_query(mgr, query)
        
        # Doğrulama Mantığı
        is_passed = False
        fallback_msg = "Sorry, there is no information about this topic in the provided documents."
        
        if expected_type == "negative":
            # Negatif testlerde tam olarak fallback mesajı dönmeli
            if response.strip() == fallback_msg:
                is_passed = True
        elif expected_type == "positive":
            # Pozitif testlerde uydurma olmayan gerçek bilgi ve Kaynak/Source atfı dönmeli
            if fallback_msg not in response and ("Source:" in response or "Kaynak:" in response):
                is_passed = True

        if is_passed:
            passed_tests += 1
            status = "PASSED"
        else:
            status = "FAILED"

        results.append({
            "id": i+1,
            "query": query,
            "expected_type": expected_type,
            "status": status,
            "response": response
        })

    # Raporlama Ekranı
    print("\n====================================================")
    print("            FONKSİYONEL TEST ÖZET RAPORU            ")
    print("====================================================")
    print(f"Toplam Çalıştırılan: {total_tests}")
    print(f"Başarılı (Passed)  : {passed_tests}")
    print(f"Başarısız (Failed) : {total_tests - passed_tests}")
    print(f"Başarı Oranı       : %{(passed_tests/total_tests)*100:.1f}")
    print("----------------------------------------------------")
    
    for r in results:
        print(f"Test #{r['id']} | [{r['status']}] | Tip: {r['expected_type'].upper()}")
        print(f"Sorgu: {r['query']}")
        print(f"Yanıt: {r['response']}")
        print("-" * 50)

if __name__ == "__main__":
    run_functional_tests()
