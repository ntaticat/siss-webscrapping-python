from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup
import requests
import json
from dataclasses import dataclass, asdict
import re

BASE_URL = "https://serviciosocial.ipn.mx"
MAIN_PAGE_URL = "/infoServSoc/InfoServSocListaPrsttrPerf.do?cvePerfil=53"


@dataclass
class ActividadPrestatario:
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


def give_format_text(text):
    return " ".join(text.strip().split())


def get_pages_urls(page_url):
    try:
        response = requests.get(page_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")
        return [a["href"] for a in soup.find_all("a", text="Ver") if a.get("href")]
    except requests.RequestException as e:
        print(f"Error al obtener URLs: {e}")
        return []


def get_page_values_arr(page_url):
    try:
        response = requests.get(page_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")

        tabla_contenedor = soup.find_all("div", class_="tabla")
        if len(tabla_contenedor) < 2:
            return []

        contenido_divs = tabla_contenedor[1].find_all("div")
        actividades_arr = []

        field_names = [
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

        for i in range(0, len(contenido_divs), len(field_names)):
            actividad = ActividadPrestatario()
            for j, field in enumerate(field_names):
                if i + j < len(contenido_divs):
                    setattr(
                        actividad, field, give_format_text(contenido_divs[i + j].text)
                    )
            actividades_arr.append(actividad)

        return actividades_arr

    except requests.RequestException as e:
        print(f"Error al obtener valores de la página {page_url}: {e}")
        return []


def get_all_pages_values_arr_parallel(pages_urls, max_workers=10):
    """Obtiene todas las actividades usando hilos para acelerar descargas."""
    actividades_arr = []
    print("NUMERO PAGINAS:", len(pages_urls))

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_url = {
            executor.submit(get_page_values_arr, BASE_URL + url): url
            for url in pages_urls
        }
        for idx, future in enumerate(as_completed(future_to_url), start=1):
            result = future.result()
            print(f"### PAGINA {idx} COMPLETADA ###")
            actividades_arr.extend(result)

    return actividades_arr


if __name__ == "__main__":
    pages_urls = get_pages_urls(BASE_URL + MAIN_PAGE_URL)
    activities_arr = get_all_pages_values_arr_parallel(pages_urls, max_workers=10)

    print("SE HAN OBTENIDO TODOS LOS DATOS ###")
    activities_json = json.dumps(
        [asdict(act) for act in activities_arr], ensure_ascii=False, indent=2
    )

    with open("pages_data.json", "w", encoding="utf-8") as outfile:
        outfile.write(activities_json)

    print("SE HA GUARDADO EL JSON ###")
