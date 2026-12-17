"""Run a batch of fictional inbound references through the local simulator with Selenium."""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, dataclass
from pathlib import Path
import re
from time import perf_counter
from urllib.parse import urlsplit

REF = re.compile(r"INB-\d{4}", re.ASCII)

@dataclass
class Outcome:
    reference: str
    status: str
    detail: str
    elapsed_seconds: float

def local_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost"} or parts.username or parts.password:
        raise ValueError("Este projeto aceita exclusivamente o simulador local via HTTP.")
    return url.rstrip("/") + "/"

def read_references(path: Path) -> list[str]:
    results = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "reference" not in reader.fieldnames:
            raise ValueError("CSV deve conter a coluna reference.")
        for row in reader:
            ref = (row.get("reference") or "").strip().upper()
            if not REF.fullmatch(ref):
                raise ValueError(f"Referência inválida na linha {reader.line_num}.")
            if ref not in results:
                results.append(ref)
    if not results:
        raise ValueError("Nenhuma referência informada.")
    return results

def process(driver, url: str, reference: str, timeout: float = 8) -> Outcome:
    from selenium.common.exceptions import WebDriverException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    started = perf_counter()
    def outcome(status, detail):
        return Outcome(reference,status,detail,round(perf_counter()-started,3))

    try:
        driver.get(local_url(url))
        wait = WebDriverWait(driver,timeout)
        search = wait.until(EC.element_to_be_clickable((By.ID,"reference")))
        search.clear()
        search.send_keys(reference)
        driver.find_element(By.ID,"search").click()
        wait.until(lambda d: d.find_elements(By.ID,f"row-{reference}") or d.find_elements(By.ID,"empty"))
        rows = driver.find_elements(By.ID,f"row-{reference}")
        if not rows:
            return outcome("NOT_FOUND","Referência não localizada.")
        status = rows[0].get_attribute("data-status")
        if status == "BLOCKED":
            return outcome("BLOCKED","Nenhuma ação executada.")
        if status == "DISPATCHED":
            return outcome("ALREADY_DISPATCHED","Nenhuma ação duplicada.")
        if status != "READY":
            return outcome("ERROR","Estado inesperado.")
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR,f'[data-testid="dispatch-{reference}"]'))).click()
        code = wait.until(EC.presence_of_element_located((By.ID,"result"))).get_attribute("data-code")
        if code not in {"DISPATCHED","ALREADY_DISPATCHED","BLOCKED","NOT_FOUND"}:
            return outcome("ERROR","Resposta inesperada do simulador.")
        return outcome(code,"Resposta confirmada.")
    except WebDriverException as exc:
        # Do not retry clicks blindly: the result may be uncertain.
        return outcome("ERROR",f"Falha de navegador ({type(exc).__name__}); verificar estado antes de repetir.")

def write_report(rows: list[Outcome], path: Path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8",newline="") as handle:
        writer = csv.DictWriter(handle,fieldnames=["reference","status","detail","elapsed_seconds"])
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)

def new_driver(visible=False):
    from selenium import webdriver
    options = webdriver.ChromeOptions()
    if not visible:
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1280,900")
    # CI runners may need these flags; use only for the local demo.
    options.add_argument("--disable-dev-shm-usage")
    return webdriver.Chrome(options=options)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=Path("examples/inbounds.csv"))
    parser.add_argument("--output",type=Path,default=Path("runtime/report.csv"))
    parser.add_argument("--url",default="http://127.0.0.1:8765")
    parser.add_argument("--visible",action="store_true")
    args = parser.parse_args()
    refs = read_references(args.input)
    url = local_url(args.url)
    driver = new_driver(args.visible)
    try:
        outcomes = [process(driver,url,ref) for ref in refs]
    finally:
        driver.quit()
    write_report(outcomes,args.output)
    for result in outcomes:
        print(f"{result.reference}: {result.status} ({result.elapsed_seconds:.2f}s)")
    print(f"Relatório: {args.output}")
    raise SystemExit(1 if any(r.status == "ERROR" for r in outcomes) else 0)

if __name__=="__main__":
    main()
