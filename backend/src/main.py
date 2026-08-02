from fastapi import FastAPI

app = FastAPI(
    title="UrbanRouter API",
    description="API for the UrbanRouter collaborative urbanism platform",
    version="1.0.0"
)

@app.get("/")
def read_root():
    return {"message": "Welcome to UrbanRouter API"}
