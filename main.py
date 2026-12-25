from fastapi import FastAPI, Request, Response, Depends, Security, HTTPException, status
from fastapi.security import APIKeyHeader
from pathlib import Path
import secrets
from os import getenv
import base64
import uuid
from datetime import datetime, timezone, timedelta
from pydantic import BaseModel
from typing import List
from contextlib import asynccontextmanager
import db

@asynccontextmanager
async def lifespan(app : FastAPI):
    print("DB init Started", flush=True)
    db.init_db()
    print("DB init End", flush=True)
    yield

app = FastAPI(lifespan=lifespan)

PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

IST = timezone(timedelta(hours=5, minutes=30))

class RecieverData(BaseModel):
    opened_time : datetime
    source : str
    ip : str
    user_agent : str
    fetch_dest : str | None = None
    refferer : str | None = None
    self_fetch : bool = False # to check if i opened it myself on gmail

class GeneratePixelData(BaseModel):
    sent_to : str
    subject : str
    sent_by : str

class EmailData(GeneratePixelData):
    created_time : datetime
    reciever_data : List[RecieverData] = [] # log every open

# sent_emails : dict[str, EmailData] = {}

KEY = getenv("LOGIN_KEY")
api_key_from_header = APIKeyHeader(name="API-KEY", auto_error=True)

def classify_source(user_agent: str) -> str:
    user_agent = user_agent.lower()
    if "googleimageproxy" in user_agent:
        return "gmail_proxy"
    if "mozilla" in user_agent and "applewebkit" in user_agent and "cfnetwork" in user_agent:
        return "apple_mail_proxy"
    if "outlook" in user_agent or "microsoft" in user_agent:
        return "outlook"
    return "direct_or_other"

def get_ip(ip_list : str | None, host : str | None):
    ip_src = 'unknown'
    if ip_list:
        ip_src = ip_list.split(',')[0].strip()
    elif host:
        ip_src = host.strip()
    return ip_src

def verify_key(api_key : str = Security(api_key_from_header)):
    if not KEY or not secrets.compare_digest(KEY.encode(), api_key.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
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

    created_time = datetime.now(IST)
    
    entered_data = db.create_email(email_id=id,
                    **data.model_dump(),
                    created_time=created_time)
    
    img_url_created = f"{str(request.base_url).rstrip('/')}/track/{id}.png"

    return {
        "tracking_id": id,
        "tracking_url": img_url_created,
        "html_tag": f'<img src="{img_url_created}" width="1" height="1" alt="" />',
        "record": entered_data
    }

@app.get('/track/{tracking_id}.png')
async def reister_track(tracking_id : str, request : Request):
    forwarded_for = request.headers.get("x-forwarded-for") # to get ip path src to dest, otherwise we see our host's rev proxy ip
    host = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent", "unknown")

    pixel_data = Response(
        content = PIXEL_PNG,
        media_type='image/png', # else it becomes json
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"} # else second ope might not register
    )
    
    curr_time = datetime.now(IST)
    entry = db.check_if_exist(tracking_id)

    if not (entry and (curr_time - entry['created_time']) > timedelta(seconds=10)):
        return pixel_data

    db.log_open(
        email_id=tracking_id,
        opened_time=curr_time,
        source=classify_source(user_agent=user_agent),
        ip=get_ip(forwarded_for, host),
        user_agent=user_agent,
        fetch_dest=request.headers.get("sec-fetch-dest"),
        refferer=request.headers.get("referer"),
    )

    return pixel_data

@app.get('/list', dependencies=[Depends(verify_key)])
async def list_all():
    emails = db.list_emails()
    return {
        'All_Mails' : emails,
        'Read_Mails' : {k : v for k, v in emails.items() if v["reciever_data"]}
    }