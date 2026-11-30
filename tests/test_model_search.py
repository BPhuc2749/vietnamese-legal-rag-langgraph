"""Manual model connectivity check. Never calls the API during test collection."""

from app.config import settings


def main():
    from google import genai

    client = genai.Client(api_key=settings.google_api_key)
    response = client.models.generate_content(
        model=settings.llm_model,
        contents="Xin chào",
    )
    print(response.text)


if __name__ == "__main__":
    main()
