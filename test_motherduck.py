import duckdb
import os 

# Eklenti klasörünü D sürücüsünde bir yere yönlendir
extension_path = r'D:\DuckDB_Extensions'

# Eğer klasör yoksa Python'ın oluşturmasını sağlayalım
if not os.path.exists(extension_path):
    os.makedirs(extension_path)

os.environ['DUCKDB_EXTENSION_DIRECTORY'] = extension_path

# Test edilecek token
my_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJlbWFpbCI6Im1laG1ldC5vazFAb2dyLnNha2FyeWEuZWR1LnRyIiwibWRSZWdpb24iOiJhd3MtZXUtY2VudHJhbC0xIiwic2Vzc2lvbiI6Im1laG1ldC5vazEub2dyLnNha2FyeWEuZWR1LnRyIiwicGF0IjoiNDk1RExvamtZZEZ1dmVzYXlVTFByaDhFelZpLXpEeTAzOEFYYWRsLUdpQSIsInVzZXJJZCI6ImM4OThiZGNjLTAwYjYtNDQyNi04MjQyLWJhNGRmMTNkMWZkZiIsImlzcyI6Im1kX3BhdCIsInJlYWRPbmx5IjpmYWxzZSwidG9rZW5UeXBlIjoicmVhZF93cml0ZSIsImlhdCI6MTc3NTkxNTc0MX0.fZ9uQxAKH1_dzx2DxHlPgyEQ5fmOntlavmL4FQVGQVE"

try:
    # Token'ı konfigürasyon olarak vererek bağlanın
    con = duckdb.connect("md:", config={"motherduck_token": my_token})
    
    # Bağlantıyı doğrulamak için bir sorgu çalıştırın
    result = con.sql("SELECT md_current_client_duckdb_id()").fetchone()
    
    print(f"✅ Bağlantı Başarılı! DuckDB ID: {result[0]}")
except Exception as e:
    print(f"❌ Bağlantı Hatası: {e}")



