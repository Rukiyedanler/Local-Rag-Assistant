import json
import os
import shutil

def main():
    json_path = "archive/arxiv-metadata-oai-snapshot.json"
    data_dir = "data"
    
    print("====================================================")
    # 5. Hafta kapsamında ArXiv veri setini örnekleme (sampling) adımı
    print(" ArXiv Veri Seti Örnekleme ve Hazırlama ")
    print("====================================================")
    
    if not os.path.exists(json_path):
        print(f"Hata: '{json_path}' bulunamadı. Lütfen dosya yolunu kontrol edin.")
        return

    # Önce mevcut data klasöründeki eski kılavuz dosyalarını temizleyelim
    if os.path.exists(data_dir):
        print(f"[*] '{data_dir}/' altındaki eski dosyalar temizleniyor...")
        for filename in os.listdir(data_dir):
            file_path = os.path.join(data_dir, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except Exception as e:
                print(f"Hata: {file_path} silinemedi. {e}")
    else:
        os.makedirs(data_dir)

    print("[*] ArXiv veri setinden ilk 250 makale okunuyor...")
    
    # 250 adet makale kaydı okuyup arxiv_sample.txt dosyasına yazacağız
    sample_count = 250
    output_file = os.path.join(data_dir, "arxiv_sample.txt")
    
    papers = []
    
    # Bellek verimliliği için satır satır (streaming) okuyoruz
    with open(json_path, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if idx >= sample_count:
                break
            try:
                paper = json.loads(line.strip())
                papers.append(paper)
            except Exception as e:
                print(f"Satır {idx} ayrıştırılamadı: {e}")
                
    print(f"[+] {len(papers)} adet makale başarıyla ayrıştırıldı.")
    
    # Makaleleri biçimlendirerek yazma
    with open(output_file, "w", encoding="utf-8") as out:
        for i, paper in enumerate(papers):
            # Abstract içindeki gereksiz satır sonlarını temizleyelim
            abstract_clean = " ".join(paper["abstract"].replace("\n", " ").split())
            
            record = f"[Başlık]: {paper['title'].strip()}\n"
            record += f"[Yazarlar]: {paper['authors'].strip()}\n"
            record += f"[Kategoriler]: {paper['categories'].strip()}\n"
            record += f"[Özet]: {abstract_clean}"
            
            # Son makale hariç aralara çift satır sonu koyuyoruz (paragraf chunking için)
            if i < len(papers) - 1:
                out.write(record + "\n\n")
            else:
                out.write(record)
                
    print(f"[+] '{output_file}' dosyası başarıyla oluşturuldu!")
    print("----------------------------------------------------")

if __name__ == "__main__":
    main()
