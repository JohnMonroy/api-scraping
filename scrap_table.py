import requests
from bs4 import BeautifulSoup
import boto3
import uuid
from botocore.exceptions import ClientError

TABLE_NAME = "TablaWebScrapping"

def create_table_if_not_exists():
    dynamodb = boto3.client("dynamodb")

    try:
        dynamodb.describe_table(TableName=TABLE_NAME)
    except dynamodb.exceptions.ResourceNotFoundException:
        dynamodb.create_table(
            TableName=TABLE_NAME,
            AttributeDefinitions=[
                {"AttributeName": "id", "AttributeType": "S"}
            ],
            KeySchema=[
                {"AttributeName": "id", "KeyType": "HASH"}
            ],
            BillingMode="PAY_PER_REQUEST"
        )
        waiter = dynamodb.get_waiter("table_exists")
        waiter.wait(TableName=TABLE_NAME)


def run_scraping():
    create_table_if_not_exists()

    url = "https://ultimosismo.igp.gob.pe/ultimo-sismo/sismos-reportados"
    html = requests.get(url, timeout=10).text
    soup = BeautifulSoup(html, "html.parser")

    table = soup.find("table")
    tbody = table.find("tbody")
    rows = tbody.find_all("tr")

    resultados = []
    for r in rows:
        cols = r.find_all("td")
        fila = [c.get_text(strip=True) for c in cols]
        resultados.append(fila)

    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(TABLE_NAME)

    scan = table.scan()
    with table.batch_writer() as batch:
        for item in scan.get("Items", []):
            batch.delete_item(Key={'id': item["id"]})

    for i, fila in enumerate(resultados, start=1):
        item = {
            "id": str(uuid.uuid4()),
            "numero": i,
            "codigo": fila[0],
            "referencia": fila[1]
        }
        table.put_item(Item=item)

    return len(resultados)


# ---------- ESTA FUNCIÓN ES LA QUE USA LAMBDA ----------
def lambda_handler(event, context):
    count = run_scraping()
    return {
        "statusCode": 200,
        "body": f"{count} sismos guardados correctamente"
    }
