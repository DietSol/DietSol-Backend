


from pydantic_settings import BaseSettings, SettingsConfigDict



class Settings(BaseSettings):
    """
    Application configuration loaded from environment variables.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"   
    )

    
    DATABASE_URL:str="postgresql+psycopg://postgres:admin123@localhost:5432/dietsol_db"
    SECRET_KEY :str
    ALGORITHM :str= "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES:int= 30
    RESEND_API_KEY:str
    EMAIL_FROM:str="DietSol <onboarding@resend.dev>"
    FRONTEND_URL: str = "http://localhost:5173"

settings = Settings()

