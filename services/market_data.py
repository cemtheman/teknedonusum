import re
import urllib.request
import xml.etree.ElementTree as ET

import streamlit as st


# Helper function to fetch TCMB EUR Rate online
@st.cache_data(
    ttl=300,
    show_spinner="Güncel kur verisi alınıyor...",
)
def fetch_tcmb_eur():
  try:
    url = "https://www.tcmb.gov.tr/kurlar/today.xml"
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    )
    with urllib.request.urlopen(req, timeout=5) as response:
      xml_data = response.read()
    root = ET.fromstring(xml_data)
    for currency in root.findall("Currency"):
      if currency.attrib.get("CurrencyCode") == "EUR":
        forex_selling = currency.find("ForexSelling").text
        if forex_selling:
          rate = float(forex_selling)
          if 30 <= rate <= 120:
            return rate, True
  except Exception:
    pass
  return 55.50, False  # Fallback varsayılan değer


# Helper function to fetch Aytemiz Mugla / Ortaca Diesel price online
@st.cache_data(
    ttl=300,
    show_spinner="Güncel yakıt fiyatı alınıyor...",
)
def fetch_aytemiz_diesel():
  try:
    url = "https://www.aytemiz.com.tr/akaryakit-fiyatlari/motorin-fiyatlari/mugla-motorin-fiyati"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
        },
    )
    with urllib.request.urlopen(req, timeout=8) as response:
      html = response.read().decode("utf-8")

    # Aytemiz omits closing tags. Match the named column within one row.
    header, body = re.split(r"<tbody\b[^>]*>", html, maxsplit=1, flags=re.I)
    headers = re.split(r"<th\b[^>]*>", header.rsplit("<thead", 1)[-1], flags=re.I)[1:]
    index = next(i for i, name in enumerate(headers)
                 if "Motorin (Aytemiz Dizel)" in name and "TL/lt" in name)
    for row in re.split(r"<tr\b[^>]*>", body, flags=re.I)[1:]:
      cells = [re.sub(r"<[^>]*>", "", cell).strip()
               for cell in re.split(r"<td\b[^>]*>", row, flags=re.I)[1:]]
      if cells and cells[0].upper() == "ORTACA":
        price = float(cells[index].replace(",", "."))
        if 30 <= price <= 180:
          return price, True
        break
  except Exception:
    pass

  return 81.81, False  # Fallback varsayılan motorin değeri
