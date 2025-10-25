import streamlit as st
import pandas as pd
import geopandas as gpd
import folium
from streamlit_folium import st_folium
import mapclassify  # Diperlukan oleh folium.Choropleth
import altair as alt # Untuk grafik yang lebih baik

# --- 1. PENGATURAN HALAMAN (Harus jadi perintah st pertama) ---
st.set_page_config(
    page_title="Dasbor Analisis Ketimpangan Spasial DKI Jakarta",
    page_icon="🏙️",
    layout="wide", # Menggunakan layout 'wide' agar peta lebih lebar
)

# --- 2. JUDUL APLIKASI ---
st.title("🏙️ Dasbor Analisis Ketimpangan Layanan Publik DKI Jakarta")
st.markdown("Sebuah *Decision Support System* (DSS) berbasis *unsupervised clustering* untuk identifikasi pola ketimpangan spasial di 267 kelurahan.")

# --- 3. FUNGSI MEMUAT DATA (DENGAN CACHING) ---
@st.cache_data
def load_data_from_artifacts():
    """
    Memuat 2 file artefak utama yang dihasilkan oleh notebook .ipynb:
    1. data_peta_cluster_web.geojson
    2. cluster_summary_interpretation.csv
    """
    try:
        # Artefak 4: Memuat data peta web yang sudah disederhanakan
        gdf = gpd.read_file('data_peta_cluster_web.geojson')
        
        # Artefak 3: Memuat data interpretasi cluster
        df_summary = pd.read_csv('cluster_summary_interpretation.csv', index_col=0)
        
        # Membuat kolom 'Tipe Klaster' untuk legenda yang lebih cantik
        gdf['Tipe Klaster'] = 'Klaster ' + gdf['cluster'].astype(str)
        df_summary.index = 'Klaster ' + df_summary.index.astype(str)
        
        return gdf, df_summary
    
    except FileNotFoundError as e:
        st.error(f"FATAL ERROR: File data tidak ditemukan. Pastikan file-file berikut ada di folder yang sama dengan app.py:\n"
                 f"1. `data_peta_cluster_web.geojson`\n"
                 f"2. `cluster_summary_interpretation.csv`\n\n"
                 f"Detail Error: {e}")
        return None, None
    except Exception as e:
        st.error(f"Terjadi error saat memuat data: {e}")
        return None, None

# Muat datanya
gdf, df_summary = load_data_from_artifacts()

# Hentikan aplikasi jika data gagal dimuat
if gdf is None:
    st.stop()

# --- 4. MEMBUAT TAMPILAN TAB (LEBIH INFORMATIF & JELAS) ---
tab_map, tab_analysis, tab_method = st.tabs([
    "🗺️ Peta Klaster Ketimpangan", 
    "📊 Profil & Rekomendasi Klaster", 
    "🔬 Metodologi & Data Explorer"
])

# ======================================================================
# --- TAB 1: PETA KLASTER KETIMPANGAN ---
# ======================================================================
with tab_map:
    st.header("Peta Klaster Ketimpangan Layanan Publik")
    st.markdown("""
    Peta ini menunjukkan 267 kelurahan di DKI Jakarta, diwarnai berdasarkan 4 klaster (tipe) ketimpangan yang ditemukan oleh model *K-Means*. 
    Setiap warna mewakili satu "tipe" kelurahan dengan karakteristik unik. Arahkan kursor (hover) ke sebuah kelurahan untuk melihat detailnya.
    """)

    # Tentukan koordinat tengah Jakarta
    jakarta_center = [-6.2088, 106.8456]
    m = folium.Map(location=jakarta_center, zoom_start=11, tiles="cartodbdarkmatter")

    #
    # ### (WAJIB DISESUAIKAN!) ###
    #
    # Gunakan nama kolom yang sama persis dengan yang Anda gunakan di kode sebelumnya.
    #
    KEY_COLUMN = 'WADMKD' # <-- Nama kolom Kelurahan di GeoJSON Anda
    KEC_COLUMN = 'WADMKC' # <-- Nama kolom Kecamatan di GeoJSON Anda
    PENDUDUK_COL = 'penduduk_total_per_kelurahan_total_penduduk' # <-- Nama kolom Penduduk Anda
    #
    # ### -------------------- ###
    #

    if KEY_COLUMN not in gdf.columns:
        st.error(f"Kolom Kunci '{KEY_COLUMN}' tidak ditemukan di data peta! Harap perbarui variabel 'KEY_COLUMN' di app.py")
    else:
        # Buat Peta Warna (Choropleth)
        choropleth = folium.Choropleth(
            geo_data=gdf,
            data=gdf,
            columns=[KEY_COLUMN, 'cluster'],        # Gunakan kolom 'cluster' (numerik)
            key_on=f'feature.properties.{KEY_COLUMN}', 
            fill_color='Set1',                    # Skema warna KATEGORIKAL (Set1, Paired, Accent)
            fill_opacity=0.7,
            line_opacity=0.3,
            legend_name='Tipe Klaster Ketimpangan',
            highlight=True, 
        ).add_to(m)

        # Siapkan kolom untuk tooltip
        tooltip_fields = [
            KEY_COLUMN, 
            KEC_COLUMN,
            'Tipe Klaster', 
            PENDUDUK_COL,
            'Persentase Penduduk Miskin'
        ]
        tooltip_aliases = [
            'Kelurahan:', 
            'Kecamatan:', 
            'Tipe Klaster:', 
            'Total Penduduk:', 
            'Persen Miskin:'
        ]

        # Filter fields agar hanya yang ada di data yang ditampilkan (anti-error)
        tooltip_fields_exist = [f for f in tooltip_fields if f in gdf.columns]
        tooltip_aliases_exist = [tooltip_aliases[i] for i, f in enumerate(tooltip_fields) if f in gdf.columns]

        # Tambahkan Tooltip (Info saat di-hover)
        folium.GeoJson(
            gdf,
            style_function=lambda x: {'fillOpacity': 0, 'color': 'none', 'weight': 0}, # Layer transparan
            tooltip=folium.features.GeoJsonTooltip(
                fields=tooltip_fields_exist,
                aliases=tooltip_aliases_exist,
                sticky=False,
                localize=True,
                style="""
                    background-color: #F0EFEF;
                    color: black;
                    border: 2px solid black;
                    border-radius: 3px;
                    box-shadow: 3px;
                """
            )
        ).add_to(choropleth) 

        # Tampilkan peta di Streamlit
        st_folium(m, width=1200, height=600, returned_objects=[])

# ======================================================================
# --- TAB 2: PROFIL & REKOMENDASI KLASTER ---
# ======================================================================
with tab_analysis:
    st.header("📊 Profil & Rekomendasi Mitigasi per Klaster")
    st.write("""
    Bagian ini adalah inti dari temuan penelitian. Tabel ringkasan di bawah menunjukkan **nilai rata-rata** dari setiap fitur yang digunakan model,
    diwarnai berdasarkan *heatmap* (nilai tinggi berwarna terang). Gunakan ini untuk memahami "kepribadian" atau "tipe" dari setiap klaster.
    """)
    
    # Menampilkan dataframe dengan styling (heatmap) agar mudah dibaca
    st.dataframe(df_summary.style.background_gradient(cmap='viridis', axis=0), use_container_width=True)
    
    st.divider()
    
    #
    # ### (WAJIB DIISI OLEH PENELITI!) ###
    #
    # Berdasarkan tabel 'df_summary' di atas, tulis interpretasi Anda di sini.
    # Ini adalah bagian terpenting untuk jurnal Anda (Diskusi & Rekomendasi).
    #
    PROFIL_KLASTER = {
        0: {
            "nama": "Klaster 0: Prioritas Intervensi Mendesak (Contoh)",
            "deskripsi": "Kelurahan di klaster ini menunjukkan **tingkat kemiskinan tertinggi** dan **kepadatan penduduk yang sangat tinggi**. Namun, ketersediaan layanan publik esensial seperti **pendidikan per 10k warga** dan **taman per 10k warga** adalah yang **terendah** di antara semua klaster. Infrastruktur jalan dan rel juga minim.",
            "rekomendasi": "Klaster ini harus menjadi **prioritas utama** untuk intervensi kebijakan.\n"
                          "1.  **Program Kesejahteraan Sosial:** Bantuan langsung tunai dan program padat karya untuk menanggulangi kemiskinan.\n"
                          "2.  **Peningkatan Layanan Dasar:** Pembangunan unit sekolah baru (USD) atau sekolah filial untuk meningkatkan rasio layanan pendidikan.\n"
                          "3.  **Infrastruktur Hijau:** Pembuatan taman-taman lingkungan (RPTRA) baru untuk meningkatkan kualitas hidup.\n"
                          "4.  **Aksesibilitas:** Perbaikan jalan lingkungan dan penambahan rute angkutan mikro (JakLingko) untuk terhubung ke hub transportasi utama."
        },
        1: {
            "nama": "Klaster 1: Area Komersial & Pusat Kota (Contoh)",
            "deskripsi": "Klaster ini memiliki **kepadatan infrastruktur tertinggi** (jalan, rel, rute TJ) dan **ketersediaan amenitas** (minimarket, SPBU) yang sangat tinggi. Tingkat kemiskinan relatif rendah. Namun, kepadatan penduduk juga tinggi, menunjukkan karakter sebagai pusat aktivitas urban.",
            "rekomendasi": "Fokus pada **manajemen dan pemeliharaan** layanan.\n"
                          "1.  **Manajemen Transportasi:** Fokus pada pengurangan kemacetan melalui manajemen lalu lintas yang lebih baik.\n"
                          "2.  **Kualitas Lingkungan:** Mitigasi polusi udara dan kebisingan dari aktivitas komersial dan transportasi yang padat."
        },
        2: {
            "nama": "Klaster 2: Area Pemukiman Terencana (Contoh)",
            "deskripsi": "Klaster ini menunjukkan profil yang **paling seimbang**. Tingkat kemiskinan **paling rendah**, dan ketersediaan layanan seperti **pendidikan dan taman** berada di tingkat **terbaik**. Kepadatan penduduk moderat. Ini mewakili area pemukiman yang terencana dengan baik.",
            "rekomendasi": "**Menjadi Model Percontohan (Benchmark)**.\n"
                          "1.  **Konservasi Kualitas:** Mempertahankan kualitas layanan dan ruang terbuka hijau yang ada.\n"
                          "2.  **Studi Tiru:** Kebijakan tata ruang dari kelurahan di klaster ini dapat direplikasi di area pengembangan baru."
        },
        3: {
            "nama": "Klaster 3: Area Sub-urban & Berkembang (Contoh)",
            "deskripsi": "Klaster ini memiliki **kepadatan penduduk terendah** dan tingkat kemiskinan yang moderat. Profil layanannya berada di 'tengah-tengah', tidak kekurangan secara drastis tetapi juga tidak berlebih. Ini mungkin mewakili area pinggiran kota (sub-urban) yang masih dalam tahap pengembangan.",
            "rekomendasi": "**Pembangunan Terarah (Guided Development)**.\n"
                          "1.  **Perencanaan Tata Ruang:** Pastikan pembangunan baru diimbangi dengan penyediaan fasilitas umum (sekolah, taman) secara proporsional.\n"
                          "2.  **Peningkatan Konektivitas:** Fokus pada peningkatan infrastruktur jalan dan rel untuk menghubungkan area ini ke pusat kota."
        }
        # ... sesuaikan jumlah klaster (0, 1, 2, 3) dengan hasil Anda
    }
    #
    # ### -------------------- ###
    #
    
    st.header("Detail Profil, Interpretasi, dan Rekomendasi")
    st.write("Klik untuk membuka detail setiap klaster.")

    # Hitung jumlah kelurahan di tiap klaster
    cluster_counts = gdf['Tipe Klaster'].value_counts().sort_index()

    # Buat expander untuk setiap klaster
    for i, cluster_name in enumerate(df_summary.index):
        if i in PROFIL_KLASTER:
            profil = PROFIL_KLASTER[i]
            
            with st.expander(f"**{profil['nama']}** ({cluster_counts.get(cluster_name, 0)} Kelurahan)"):
                
                st.subheader("Deskripsi & Interpretasi:")
                st.markdown(profil['deskripsi'])
                
                st.subheader("Rekomendasi Kebijakan / Mitigasi:")
                st.markdown(profil['rekomendasi'])
                
                st.divider()
                st.subheader(f"Grafik Profil Fitur: {cluster_name}")
                
                # Siapkan data untuk grafik
                chart_data = df_summary.loc[cluster_name].reset_index()
                chart_data.columns = ['Fitur', 'Nilai Rata-rata']
                
                # Buat grafik bar horizontal dengan Altair
                chart = alt.Chart(chart_data).mark_bar().encode(
                    x=alt.X('Nilai Rata-rata:Q', title='Nilai Rata-rata (Ternormalisasi)'),
                    y=alt.Y('Fitur:N', title='Fitur', sort='-x')
                ).properties(
                    title=f'Profil Fitur untuk {cluster_name}'
                )
                st.altair_chart(chart, use_container_width=True)

# ======================================================================
# --- TAB 3: METODOLOGI & DATA EXPLORER ---
# ======================================================================
with tab_method:
    st.header("🔬 Metodologi & Sumber Data")
    
    st.subheader("Alur Proses Analisis")
    st.image("https://i.imgur.com/gYf4gKk.png", caption="Diagram Alur Proses Analisis Data")
    st.write("""
    1.  **Pengumpulan Data:** Data spasial (peta) dan data tabular (CSV) dikumpulkan dari berbagai sumber, termasuk `data.jakarta.go.id` dan BPS.
    2.  **Pra-pemrosesan (QGIS):** Semua data digabungkan di QGIS. Dilakukan proses *Spatial Join* (menghitung jumlah fasilitas per kelurahan) dan *Normalization* (menghitung fasilitas per 10.000 warga, infrastruktur per km²) untuk menciptakan dataset "matang".
    3.  **Pelatihan Model (Python - `analysis_model_training.ipynb`):** Dataset matang kemudian dianalisis menggunakan algoritma *Machine Learning* **K-Means Clustering**. Model ini mengelompokkan 267 kelurahan ke dalam 4 klaster (tipe) berbeda berdasarkan kesamaan karakteristik fiturnya. 4 file artefak (model, scaler, data peta, data ringkasan) disimpan.
    4.  **Visualisasi (Streamlit - `app.py`):** Aplikasi ini memuat 4 file artefak tersebut dan menampilkannya dalam bentuk dasbor interaktif.
    """)
    
    st.subheader("Fitur (Variabel) yang Digunakan Model")
    st.write("Model K-Means dilatih menggunakan fitur-fitur ternormalisasi berikut (diambil dari `cluster_summary_interpretation.csv`):")
    features_list = df_summary.columns.tolist()
    st.dataframe(features_list, column_config={"value": "Nama Fitur"}, use_container_width=True)
    
    st.divider()
    
    st.header("Distribusi Fitur Kunci")
    st.write("Pilih fitur untuk melihat distribusinya (histogram) di 267 kelurahan.")
    
    # Pilih fitur kunci untuk histogram
    # (Ambil dari daftar fitur ternormalisasi Anda)
    key_features_for_hist = [
        'Persentase Penduduk Miskin', 
        PENDUDUK_COL, 
        'PENDIDIKAN_per_10k_Warga', 
        'TAMAN_per_10k_Warga', 
        'JALAN_per_KM2'
    ]
    # Filter agar hanya yang ada di GDF yang ditampilkan
    key_features_exist = [f for f in key_features_for_hist if f in gdf.columns]
    
    selected_feature = st.selectbox("Pilih Fitur:", key_features_exist)
    
    if selected_feature:
        # Buat histogram dengan Altair
        hist_chart = alt.Chart(gdf).mark_bar().encode(
            alt.X(selected_feature, bin=alt.Bin(maxbins=50), title=selected_feature),
            alt.Y('count()', title='Jumlah Kelurahan')
        ).properties(
            title=f"Distribusi Fitur: {selected_feature}"
        ).interactive()
        st.altair_chart(hist_chart, use_container_width=True)
        
    st.divider()
    
    st.header("Data Explorer")
    st.write("Tabel ini berisi data lengkap yang digunakan untuk analisis. Anda dapat memfilter dan mengurutkan data.")
    st.dataframe(gdf, use_container_width=True)

    st.caption("Penelitian oleh [Nama Anda] | [Afiliasi/Universitas Anda]")