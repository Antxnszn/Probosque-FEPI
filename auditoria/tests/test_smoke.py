from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


def test_carga_puerta_tramite(browser, settings):
    browser.get(settings.frontend_url.rstrip("/") + "/tramite")
    heading = WebDriverWait(browser, 15).until(
        EC.visibility_of_element_located((By.XPATH, "//h1[normalize-space()='Elige cómo entras']"))
    )
    assert heading.is_displayed()
