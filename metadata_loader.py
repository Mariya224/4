import requests
import json
from typing import Dict, List, Optional


def load_metadata_from_github(repo_url: str, file_path: str) -> Dict:
    """
    Загружает JSON метаданные NFT с GitHub
    
    Args:
        repo_url: URL репозитория GitHub (например, 'https://github.com/username/repo')
        file_path: Путь к файлу в репозитории (например, 'metadata/nft1.json')
    
    Returns:
        Словарь с метаданными NFT
    """
    # Преобразуем URL репозитория в raw URL
    if repo_url.endswith('.git'):
        repo_url = repo_url[:-4]
    
    # Убираем https://github.com/ и добавляем raw.githubusercontent.com
    if 'github.com' in repo_url:
        repo_path = repo_url.replace('https://github.com/', '').replace('http://github.com/', '')
        raw_url = f"https://raw.githubusercontent.com/{repo_path}/main/{file_path}"
    else:
        raw_url = f"{repo_url}/{file_path}"
    
    try:
        response = requests.get(raw_url)
        response.raise_for_status()
        metadata = response.json()
        return metadata
    except requests.exceptions.RequestException as e:
        raise Exception(f"Ошибка при загрузке метаданных с GitHub: {e}")


def create_metadata_uri(repo_url: str, file_path: str) -> str:
    """
    Создает URI для метаданных NFT на основе GitHub репозитория
    
    Args:
        repo_url: URL репозитория GitHub
        file_path: Путь к файлу метаданных
    
    Returns:
        URI строку для использования в NFT
    """
    if repo_url.endswith('.git'):
        repo_url = repo_url[:-4]
    
    if 'github.com' in repo_url:
        repo_path = repo_url.replace('https://github.com/', '').replace('http://github.com/', '')
        uri = f"https://raw.githubusercontent.com/{repo_path}/main/{file_path}"
    else:
        uri = f"{repo_url}/{file_path}"
    
    return uri


def load_multiple_metadata(repo_url: str, file_paths: List[str]) -> List[Dict]:
    """
    Загружает несколько файлов метаданных с GitHub
    
    Args:
        repo_url: URL репозитория GitHub
        file_paths: Список путей к файлам метаданных
    
    Returns:
        Список словарей с метаданными
    """
    metadata_list = []
    for file_path in file_paths:
        try:
            metadata = load_metadata_from_github(repo_url, file_path)
            metadata_list.append(metadata)
        except Exception as e:
            print(f"Предупреждение: не удалось загрузить {file_path}: {e}")
            metadata_list.append(None)
    
    return metadata_list


def create_nft_metadata_json(name: str, description: str, image_url: str, attributes: Optional[List[Dict]] = None) -> Dict:
    """
    Создает JSON структуру метаданных NFT в стандартном формате
    
    Args:
        name: Название NFT
        description: Описание NFT
        image_url: URL изображения
        attributes: Опциональный список атрибутов
    
    Returns:
        Словарь с метаданными в формате JSON
    """
    metadata = {
        "name": name,
        "description": description,
        "image": image_url
    }
    
    if attributes:
        metadata["attributes"] = attributes
    
    return metadata

