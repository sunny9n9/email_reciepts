from fastapi import FastAPI, Request, Response, Depends, Security, HTTPException, status
from fastapi.security import APIKeyHeader
from pathlib import Path
import secrets
from os import getenv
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

KEY = getenv("LOGIN_KEY")
api_key_from_header = APIKeyHeader(name="API-KEY", auto_error=True)

def verify_key(api_key : str = Security(api_key_from_header)):
    if not KEY or not secrets.compare_digest(KEY, api_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='INVALID KEY'
        )
    # if no exception raised, returns None, and its pass(since no exception)

@app.get('/')
async def home():
    return {
        'message' : 'link to DB mate'
    }

@app.post('/generate_links', dependencies=[Depends(verify_key)])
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
        "html_tag": f'<img src="{img_url_created}" width="1" height="1" alt="" />',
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

@app.get('/list', dependencies=[Depends(verify_key)])
async def list_all():
    return {
        'All_Mails' : sent_emails,
        'Read_Mails' : {k : v for k, v in sent_emails.items() if v.opened_time is not None}
    }