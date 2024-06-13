import configparser
import os

CONFIG_FILE = "defaults.ini"


def read_config():
    config = configparser.ConfigParser()
    if os.path.exists(CONFIG_FILE):
        config.read(CONFIG_FILE)
    return config


def update_config(config):
    with open(CONFIG_FILE, "w") as configfile:
        config.write(configfile)
