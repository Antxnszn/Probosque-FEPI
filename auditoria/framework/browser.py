from selenium import webdriver
from selenium.webdriver.firefox.options import Options


def start_browser(config):
    options = Options()
    options.binary_location = config.firefox_binary
    options.set_capability("webSocketUrl", True)
    if config.headless:
        options.add_argument("-headless")
    return webdriver.Firefox(options=options)
