from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr, Field, field_validator
from datetime import date
import json
import re
import os
import uuid
from typing import Dict, Any
from pathlib import Path

# http://127.0.0.1:8080/docs
app = FastAPI(
    title="Сервис обращений абонентов",
    description="API для сбора обращений абонентов с валидацией данных",
    version="1.0.0"
)

# Абсолютный путь к папке для сохранения файлов
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "appeals"
DATA_DIR.mkdir(exist_ok=True)

print(f" Папка для сохранения файлов: {DATA_DIR.absolute()}")


class Appeal(BaseModel):
    """
    Pydantic-модель для данных обращения абонента
    """
    last_name: str = Field(..., description="Фамилия с заглавной буквы, только кириллица")
    first_name: str = Field(..., description="Имя с заглавной буквы, только кириллица")
    birth_date: date = Field(..., description="Дата рождения")
    phone_number: str = Field(..., description="Номер телефона")
    email: EmailStr = Field(..., description="E-mail адрес")

    @field_validator('last_name', 'first_name')
    @classmethod
    def validate_cyrillic_name(cls, v: str, info) -> str:
        field_name = info.field_name

        if not v or not v.strip():
            raise ValueError(f'{field_name} не может быть пустым')

        v = v.strip()

        if not v[0].isupper():
            raise ValueError(f'{field_name} должно начинаться с заглавной буквы')

        cyrillic_pattern = re.compile(r'^[А-Яа-яЁё\- ]+$')
        if not cyrillic_pattern.match(v):
            raise ValueError(f'{field_name} должно содержать только кириллические символы, дефисы и пробелы')

        if any(char.isdigit() for char in v):
            raise ValueError(f'{field_name} не должно содержать цифр')

        return v

    @field_validator('phone_number')
    @classmethod
    def validate_phone_number(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Номер телефона не может быть пустым')

        v = v.strip()

        russian_pattern = re.compile(r'^(\+7|7|8)?[\d\- \(\)]{10,15}$')
        if not russian_pattern.match(v):
            raise ValueError('Неверный формат номера телефона. Используйте российский формат')

        return v

    @field_validator('birth_date')
    @classmethod
    def validate_birth_date(cls, v: date) -> date:
        if v > date.today():
            raise ValueError('Дата рождения не может быть в будущем')

        age = (date.today() - v).days // 365
        if age > 150 or age < 5:
            raise ValueError('Некорректный возраст')

        return v


def save_appeal_to_json(appeal_data: dict) -> str:
    """Сохранение обращения в JSON файл"""
    appeal_id = str(uuid.uuid4())
    filename = f"appeal_{appeal_id}.json"
    filepath = DATA_DIR / filename

    print(f"💾 Сохраняем файл: {filepath}")

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(appeal_data, f, ensure_ascii=False, indent=2, default=str)

    # Проверяем что файл создался
    if filepath.exists():
        print(f" Файл успешно создан: {filepath}")
    else:
        print(f" Файл не создан: {filepath}")

    return str(filepath)


@app.post("/appeal/",
          summary="Создание обращения",
          response_model=Dict[str, Any])
async def create_appeal(appeal: Appeal) -> Dict[str, Any]:
    """
    Эндпоинт для создания обращения
    """
    try:
        # Преобразуем модель в словарь
        appeal_data = appeal.model_dump()
        appeal_id = str(uuid.uuid4())
        appeal_data['appeal_id'] = appeal_id
        appeal_data['created_at'] = date.today().isoformat()

        # Сохраняем в файл
        filename = save_appeal_to_json(appeal_data)

        return {
          "status": "success",
          "message": "Обращение успешно сохранено",
          "filename": filename,
          "appeal_id": appeal_id,
          "data": appeal_data
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при сохранении: {str(e)}")


@app.get("/appeal/{appeal_id}",
         summary="Получение обращения по ID",
         response_model=Dict[str, Any])
async def get_appeal(appeal_id: str) -> Dict[str, Any]:
    """Эндпоинт для получения обращения по ID"""
    filename = f"appeal_{appeal_id}.json"
    filepath = DATA_DIR / filename

    print(f" Ищем файл: {filepath}")
    print(f" Папка существует: {DATA_DIR.exists()}")

    if DATA_DIR.exists():
        files = list(DATA_DIR.glob("*.json"))
        print(f" Файлы в папке: {[f.name for f in files]}")

    if not filepath.exists():
        print(f" Файл не найден: {filepath}")
        raise HTTPException(status_code=404, detail=f"Обращение не найдено. ID: {appeal_id}")

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            appeal_data = json.load(f)
        print(f" Файл прочитан успешно: {filename}")
        return appeal_data
    except Exception as e:
        print(f" Ошибка чтения файла: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при чтении файла: {str(e)}")


@app.get("/debug/files",
         summary="Диагностика файлов",
         response_model=Dict[str, Any])
async def debug_files():
    """Показать все файлы обращений"""
    files_info = []
    if DATA_DIR.exists():
        for filepath in DATA_DIR.glob("*.json"):
            files_info.append({
                "name": filepath.name,
                "size": filepath.stat().st_size,
                "path": str(filepath)
            })

    return {
        "data_directory": str(DATA_DIR.absolute()),
        "directory_exists": DATA_DIR.exists(),
        "files_count": len(files_info),
        "files": files_info
    }


@app.get("/",
         summary="Корневой эндпоинт",
         response_model=Dict[str, Any])
async def root() -> Dict[str, Any]:
    """Корневой эндпоинт"""
    return {
        "message": "Сервис для сбора обращений абонентов",
        "endpoints": {
            "create_appeal": "POST /appeal/",
            "get_appeal": "GET /appeal/{appeal_id}",
            "debug_files": "GET /debug/files",
            "docs": "http://127.0.0.1:8080/docs"
        }
    }


@app.get("/health",
         summary="Проверка здоровья сервиса",
         response_model=Dict[str, str])
async def health_check() -> Dict[str, str]:
    """Проверка что сервис работает"""
    return {"status": "ok", "message": "Service is running"}


if __name__ == "__main__":
    import uvicorn

    print("  Сервис обращений абонентов запущен!")
    print(f" Папка для файлов: {DATA_DIR.absolute()}")
    print("  Документация: http://127.0.0.1:8080/docs")
    print("  Диагностика: http://127.0.0.1:8080/debug/files")
    uvicorn.run(app, host="127.0.0.1", port=8080)