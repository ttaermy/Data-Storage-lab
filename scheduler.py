import schedule
import time
from etl_pipeline import run_etl

def job():
    print("Running ETL...")
    run_etl()

schedule.every(10).minutes.do(job)

for _ in range(6):
    schedule.run_pending()
    time.sleep(60)