import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import io

# Настройка страницы
st.set_page_config(
    page_title="Анализ угольных компаний",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==========================================
# ФУНКЦИЯ ЗАГРУЗКИ И ОБРАБОТКИ (С КЭШЕМ)
# ==========================================
@st.cache_data
def load_and_process_data(file_bytes):

    df = pd.read_excel(io.BytesIO(file_bytes), sheet_name=0, header=0)

    # Переименование колонок
    df = df.rename(
        columns={
            df.columns[0]: 'ID',
            df.columns[1]: 'Компания',
            df.columns[2]: 'ФО',
            df.columns[3]: 'Регион',
            df.columns[4]: '2018',
            df.columns[5]: '2020',
            df.columns[6]: '2021',
            df.columns[7]: '2023',
            df.columns[8]: 'Специализация',
            df.columns[10]: 'Вид добычи'
        }
    )

    # Удаляем пустые строки
    df = df.dropna(subset=['Компания']).copy()
    
    text_cols = ['ФО', 'Специализация', 'Вид добычи']
    for col in text_cols:
        # Переводим в строку, убираем пробелы по краям и заменяем двойные пробелы на одинарные
        df[col] = df[col].astype(str).str.strip()
        df[col] = df[col].str.replace(r'\s+', ' ', regex=True)
        # Если после очистки осталась строка "nan" (пустая ячейка), меняем её на пустоту
        df[col] = df[col].replace(['nan', 'None', ''], np.nan)
        
    # Обработка нулей и пустых ячеек
    for col in ['2018', '2020', '2021', '2023']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
        df[col] = df[col].replace(0, np.nan)

    # Считаем общую добычу по РФ
    total_18 = df['2018'].sum()
    total_20 = df['2020'].sum()
    total_21 = df['2021'].sum()
    total_23 = df['2023'].sum()

    # Темпы прироста по РФ
    g_tot_1820 = (total_20 - total_18) / total_18 if total_18 else 0
    g_tot_2021 = (total_21 - total_20) / total_20 if total_20 else 0
    g_tot_2123 = (total_23 - total_21) / total_21 if total_21 else 0

    # Темпы прироста по компаниям
    df['Темп_1820'] = (df['2020'] - df['2018']) / df['2018']
    df['Темп_2021'] = (df['2021'] - df['2020']) / df['2020']
    df['Темп_2123'] = (df['2023'] - df['2021']) / df['2021']

    # Считаем B_res и B_rec
    df['B_res'] = (
        (df['Темп_1820'] - g_tot_1820) / abs(g_tot_1820) if g_tot_1820 != 0 else 0
    )
    df['B_rec'] = (
        (df['Темп_2021'] - g_tot_2021) / abs(g_tot_2021) if g_tot_2021 != 0 else 0
    )
    df['B_res2'] = (
        (df['Темп_2123'] - g_tot_2123) / abs(g_tot_2123) if g_tot_2123 != 0 else 0
    )

    # Защита от NaN
    df[['B_res', 'B_rec']] = df[['B_res', 'B_rec']].fillna(0)

    # Бинарные значения
    df['res_bin'] = np.where(df['B_res'] > 0, 1, 0)
    df['rec_bin'] = np.where(df['B_rec'] > 0, 1, 0)

    # Классификация
    def get_class(row):
        if row['res_bin'] == 0 and row['rec_bin'] == 0:
            return 'Класс 1 (00)'
        elif row['res_bin'] == 0 and row['rec_bin'] == 1:
            return 'Класс 2 (01)'
        elif row['res_bin'] == 1 and row['rec_bin'] == 0:
            return 'Класс 3 (10)'
        elif row['res_bin'] == 1 and row['rec_bin'] == 1:
            return 'Класс 4 (11)'
        return 'Не определен'

    df['Класс'] = df.apply(get_class, axis=1)

    return df


# ==========================================
# ИНТЕРФЕЙС
# ==========================================
st.title("📊 Анализ угольных компаний")
#st.markdown(
  #  "Программа анализирует данные компаний за 2018–2023 годы и делит их на 4 класса по «стрессоустойчивости»."
#)

st.sidebar.header("Параметры анализа")
uploaded_file = st.sidebar.file_uploader("Загрузите файл Excel", type=["xlsx"])

if uploaded_file is not None:
    # Передаем байты файла в функцию с кэшем
    df = load_and_process_data(uploaded_file.getvalue())

    st.sidebar.header("Фильтры:")

    # Безопасное получение уникальных значений (на случай пустых строк)
    fo_options = ["Все"] + sorted([str(x) for x in df['ФО'].dropna().unique()])
    spec_options = ["Все"] + sorted(
        [str(x) for x in df['Специализация'].dropna().unique()]
    )
    type_options = ["Все"] + sorted(
        [str(x) for x in df['Вид добычи'].dropna().unique()]
    )

    selected_fo = st.sidebar.selectbox("Федеральный округ (ФО):", fo_options)
    selected_spec = st.sidebar.selectbox("Специализация:", spec_options)
    selected_type = st.sidebar.selectbox("Вид добычи:", type_options)

    # Применение фильтров
    df_filtered = df.copy()
    if selected_fo != "Все":
        df_filtered = df_filtered[df_filtered['ФО'].astype(str) == selected_fo]
    if selected_spec != "Все":
        df_filtered = df_filtered[
            df_filtered['Специализация'].astype(str) == selected_spec
        ]
    if selected_type != "Все":
        df_filtered = df_filtered[
            df_filtered['Вид добычи'].astype(str) == selected_type
        ]

    # Отрисовка
    col1, col2 = st.columns([1, 1])

    with col1:
        st.subheader("📋 Предварительный просмотр")
        st.caption(f"Найдено записей: {len(df_filtered)}")
        display_cols = [
            'Компания',
            'ФО',
            'Специализация',
            'Вид добычи',
            'B_res',
            'B_rec',
            'Класс'
        ]
        # Округляем для красоты
        df_display = df_filtered[display_cols].copy()
        df_display['B_res'] = df_display['B_res'].round(3)
        df_display['B_rec'] = df_display['B_rec'].round(3)
        st.dataframe(df_display, use_container_width=True, height=400)

    with col2:
        st.subheader("📈 График результатов")

        if not df_filtered.empty:
            chart_type = st.radio(
                "Тип графика:",
                ["Точечный (Квадранты)", "Линия", "Круговая"],
                horizontal=True
            )

            df_grouped = (
                df_filtered.groupby('Класс')[['B_res', 'B_rec']].mean().reset_index()
            )
            df_counts = df_filtered['Класс'].value_counts().reset_index()
            df_counts.columns = ['Класс', 'Количество']

            if chart_type == "Точечный (Квадранты)":
                fig = px.scatter(
                    df_filtered,
                    x='B_res',
                    y='B_rec',
                    color='Класс',
                    hover_name='Компания',
                    labels={'B_res': 'β_res (Ось X)', 'B_rec': 'β_rec (Ось Y)'},
                    color_discrete_sequence=px.colors.qualitative.Plotly
                )
                fig.add_hline(y=0, line_dash="dash", line_color="gray")
                fig.add_vline(x=0, line_dash="dash", line_color="gray")



            elif chart_type == "Линия":
                fig = px.line(
                    df_grouped, x='Класс', y=['B_res', 'B_rec'], markers=True,
                    labels={'value': 'Значение', 'variable': 'Показатель'},
                    color_discrete_sequence=['#1f77b4', '#ff7f0e']
                )

            elif chart_type == "Круговая":
                fig = px.pie(
                    df_counts,
                    names='Класс',
                    values='Количество',
                    color='Класс',
                    hole=0.4,
                    color_discrete_sequence=px.colors.qualitative.Plotly
                )

            fig.update_layout(margin=dict(l=0, r=0, t=30, b=0), legend_title_text='')
            st.plotly_chart(fig, use_container_width=True)

            # Сводка
            summary_text = " | ".join(
                [f"{row['Класс']}: {row['Количество']} компаний" for _, row in
                    df_counts.iterrows()]
            )
            st.info(f"**Сводка:** {summary_text}")
        else:
            st.warning("По выбранным фильтрам ничего не найдено.")

    # ЭКСПОРТ
    st.markdown("---")
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        df_filtered.to_excel(writer, index=False, sheet_name='Результаты')

    st.download_button(
        label="📥 Экспорт в Excel",
        data=buffer.getvalue(),
        file_name="coal_analysis_results.xlsx",
        mime="application/vnd.ms-excel"
    )

else:
    st.info("👈 Загрузите Excel-файл в левой панели, чтобы начать анализ.")
