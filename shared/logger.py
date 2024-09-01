from enum import IntEnum

class LogLevel(IntEnum):
    DEBUG = 100
    INFO = 50
    WARN = 25
    CRITICAL = 0


class Logger:
    def __init__(self, log_level=LogLevel.INFO):
        self.log_level = log_level

    def debug(self, msg):
        self.log(msg, level=LogLevel.DEBUG)

    def info(self, msg):
        self.log(msg, level=LogLevel.INFO)

    def warn(self, msg):
        self.log(msg, level=LogLevel.WARN)

    def log(self, msg, level):
        if level <= self.log_level:
            print(msg)
