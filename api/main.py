from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import RedirectResponse
from api.core.handle_exceptions import register_exception_handlers
from api.routers import auth, professional, staff, subscription_plan
from starlette import status

app = FastAPI()
register_exception_handlers(app)
origins = ["*"]
# Allow CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,  
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"],  
)
@app.get("/")
async def root():
    return RedirectResponse(url="/auth",status_code=status.HTTP_302_FOUND)

app.include_router(auth.router)
app.include_router(professional.router)
app.include_router(staff.router)
app.include_router(subscription_plan.router)

