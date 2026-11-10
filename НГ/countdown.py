import time
import sys
from datetime import datetime

# До какого момента идёт отсчёт: 1 января 00:00
TARGET = datetime(2027, 1, 1, 0, 0, 0)


def main() -> None:
    while True:
        left = int((TARGET - datetime.now()).total_seconds())
        if left < 0:
            print("\r🎉 Ура! 1 января, 00:00! С Новым годом!   ")
            break
        days, rem = divmod(left, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, secs = divmod(rem, 60)
        print(f"\r⏳ До Нового года: {days:02d}д {hours:02d}ч {minutes:02d}м {secs:02d}с   ",
              end="", flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
