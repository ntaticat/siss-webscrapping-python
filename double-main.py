from bs4 import BeautifulSoup
import requests
from dataclasses import dataclass, asdict
import pandas as pd
import sqlite3
from concurrent.futures import ThreadPoolExecutor, as_completed
import re

DOMAIN_NAME = "https://serviciosocial.ipn.mx"


@dataclass
class Actividad:
    nombre_actividad: str = ""
    numero_vacantes: str = ""
    nombre_prestatario: str = ""
    nombre_largo_prestatario: str = ""
    nombre_programa: str = ""
    fechaInicioTermino: str = ""
    objetivo_programa: str = ""
    justificacion_programa: str = ""
    domicilio_programa: str = ""
    nombre_representante: str = ""
    medios_contacto_representante: str = ""
    apoyos_programa: str = ""


def clean_field_value(text):
    """Limpia un valor eliminando prefijos y espacios extra."""
    if not text:
        return ""
    cleaned = re.sub(r"^[^:]+:\s*", "", text.strip())
    cleaned = " ".join(cleaned.split())
    return cleaned


def clean_actividad(actividad):
    """Limpia todos los campos de un objeto Actividad y devuelve un dict limpio."""
    data = asdict(actividad)
    return {k: clean_field_value(v) for k, v in data.items()}


def get_urls_of_detail_pages(page_url):
    """Obtiene los links de detalle de actividades de la página principal."""
    try:
        response = requests.get(page_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")
        return [a["href"] for a in soup.find_all("a", text="Ver") if a.get("href")]
    except requests.RequestException as e:
        print(f"Error al obtener URLs: {e}")
        return []


def get_activities_from_detail_page(page_url):
    """Obtiene todas las actividades de una página de detalle."""
    try:
        response = requests.get(page_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")

        divs_tabla = soup.find_all("div", class_="tabla")
        if len(divs_tabla) < 2:
            return []

        filas = divs_tabla[1].find_all("div")
        numero_filas_por_actividad = 14
        lista_actividades = []

        campos = [
            "nombre_actividad",
            "numero_vacantes",
            "nombre_prestatario",
            "nombre_largo_prestatario",
            "nombre_programa",
            "fechaInicioTermino",
            "objetivo_programa",
            "justificacion_programa",
            "domicilio_programa",
            "nombre_representante",
            "medios_contacto_representante",
            "apoyos_programa",
        ]

        for i in range(0, len(filas), numero_filas_por_actividad):
            actividad = Actividad()
            for j, campo in enumerate(campos):
                if i + j < len(filas):
                    setattr(actividad, campo, filas[i + j].text)
            # Limpiar actividad antes de añadir
            lista_actividades.append(clean_actividad(actividad))

        return lista_actividades

    except requests.RequestException as e:
        print(f"Error al procesar página {page_url}: {e}")
        return []


def get_all_activities_parallel(urls, max_workers=10):
    """Obtiene todas las actividades de todas las páginas usando hilos."""
    activities = []
    print("### OBTENIENDO ACTIVIDADES EN PARALELO ###")

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_url = {
            executor.submit(get_activities_from_detail_page, DOMAIN_NAME + url): url
            for url in urls
        }
        for idx, future in enumerate(as_completed(future_to_url), start=1):
            page_activities = future.result()
            print(
                f"### PAGINA {idx} COMPLETADA: {len(page_activities)} actividades ###"
            )
            activities.extend(page_activities)

    return activities


def save_to_db(activities, db_path="dbActividadesSiss.db"):
    """Guarda las actividades en SQLite usando Pandas."""
    if not activities:
        print("No hay actividades para guardar en la base de datos.")
        return
    df = pd.DataFrame(activities)
    with sqlite3.connect(db_path) as conn:
        df.to_sql("dbActividadesSiss", conn, if_exists="append", index=False)
    print(f"Se guardaron {len(df)} actividades en la base de datos.")


def main_scraping():
    """Pipeline completo: obtener URLs -> scrapear paralelo -> limpiar -> guardar en DB."""
    CECYT_13_INFORMATICA_PAGE = (
        "/infoServSoc/InfoServSocListaPrsttrPerf.do?cvePerfil=53"
    )
    urls = get_urls_of_detail_pages(DOMAIN_NAME + CECYT_13_INFORMATICA_PAGE)
    activities = get_all_activities_parallel(urls, max_workers=10)
    save_to_db(activities)


if __name__ == "__main__":
    main_scraping()
