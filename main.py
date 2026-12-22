from fastapi import FastAPI, Request, Response
from pathlib import Path
import base64
import uuid
from datetime import datetime
from pydantic import BaseModel

PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

class GeneratePixelData(BaseModel):
    sent_to : str
    subject : str
    sent_by : str

class EmailData(GeneratePixelData):
    sent_time : datetime
    opened_time : datetime | None = None

sent_emails : dict[str, EmailData] = {}
app = FastAPI()

@app.get('/')
async def home():
    return {
        'message' : 'idk'
    }

@app.post('/generate_links')
async def generate_Links(data : GeneratePixelData, request : Request):
    id = uuid.uuid4().hex # .hex to remove the hyphens '-'

    email_data = EmailData(**data.model_dump(),
                           sent_time=datetime.now(),
                           opened_time=None)

    sent_emails[id] = email_data
    img_url_created = f"{str(request.base_url).rstrip('/')}/track/{id}.png"

    return {
        "tracking_id": id,
        "tracking_url": img_url_created,
        "html_tag": f'<img src="{img_url_created}" width="1" height="1" style="display:none;" alt="" />',
        "record": email_data,
    }

@app.get('/track/{tracking_id}.png')
async def reister_track(tracking_id : str):
    if tracking_id in sent_emails:
        if sent_emails[tracking_id].opened_time is None:
            sent_emails[tracking_id].opened_time = datetime.now()

    return Response(
        content = PIXEL_PNG,
        media_type='image/png' # else it becomes json
        
    )

@app.get('/list')
async def list_all():
    return sent_emails