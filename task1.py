"""
Задание 1: Создание NFT коллекции и добавление 3 NFT с метаданными
"""
import asyncio
import json
from pytonlib import TonlibClient
from tonsdk.utils import to_nano, Address
from tonsdk.contract.wallet import Wallets, WalletVersionEnum
import requests
from pathlib import Path

from wallet import wallet, wallet_address, mnemonics
from mint_bodies import create_collection_mint, create_nft_mint, create_batch_nft_mint, get_collection_instance
from metadata_loader import load_metadata_from_github, create_metadata_uri, load_multiple_metadata


async def get_client():
    """Создает и инициализирует TonlibClient"""
    import os
    url = 'https://ton.org/testnet-global.config.json'
    config = requests.get(url).json()
    
    # Используем временную директорию, совместимую с Windows и Linux
    if os.name == 'nt':  # Windows
        keystore_dir = os.path.join(os.environ.get('TEMP', 'C:\\temp'), 'ton_keystore')
    else:  # Linux/Mac
        keystore_dir = '/tmp/ton_keystore'
    
    Path(keystore_dir).mkdir(parents=True, exist_ok=True)
    
    client = TonlibClient(ls_index=2, config=config, keystore=keystore_dir, tonlib_timeout=10)
    await client.init()
    
    return client


async def get_seqno(client: TonlibClient, address: str):
    """Получает seqno кошелька"""
    data = await client.raw_run_method(method='seqno', stack_data=[], address=address)
    return int(data['stack'][0][1], 16)


async def deploy_empty_collection():
    """
    1. Создает пустую NFT-коллекцию и выводит её адрес
    """
    print("=" * 60)
    print("ШАГ 1: Создание пустой NFT-коллекции")
    print("=" * 60)
    
    collection = create_collection_mint()
    state_init = collection.create_state_init()['state_init']
    collection_address = collection.address.to_string(True, True, True, True)
    
    print(f"Адрес коллекции: {collection_address}")
    
    client = await get_client()
    seqno = await get_seqno(client, wallet_address)
    
    query = wallet.create_transfer_message(
        to_addr=collection_address,
        amount=to_nano(0.05, 'ton'),
        seqno=seqno,
        state_init=state_init
    )
    
    await client.raw_send_message(query['message'].to_boc(False))
    print("Транзакция на создание коллекции отправлена!")
    print("Ожидание подтверждения...")
    await asyncio.sleep(10)  # Ждем подтверждения транзакции
    
    return collection, collection_address, client


async def mint_nft_to_collection(collection_address: str, client: TonlibClient, 
                                  item_index: int, metadata_uri: str):
    """Минтит один NFT в коллекцию"""
    body = create_nft_mint(item_index, metadata_uri)
    
    seqno = await get_seqno(client, wallet_address)
    
    query = wallet.create_transfer_message(
        to_addr=collection_address,
        amount=to_nano(0.04, 'ton'),
        seqno=seqno,
        payload=body
    )
    
    await client.raw_send_message(query['message'].to_boc(False))
    print(f"Транзакция на минт NFT #{item_index} отправлена!")
    await asyncio.sleep(5)  # Ждем подтверждения


async def get_collection_data(client: TonlibClient, collection_address: str):
    """Получает данные о коллекции"""
    try:
        data = await client.raw_run_method(
            method='get_collection_data',
            stack_data=[],
            address=collection_address
        )
        
        next_item_index = int(data['stack'][0][1], 16)
        collection_content = data['stack'][1][1]['bytes'] if 'bytes' in data['stack'][1][1] else None
        owner_address = data['stack'][2][1]['bytes'] if 'bytes' in data['stack'][2][1] else None
        
        return {
            'next_item_index': next_item_index,
            'collection_content': collection_content,
            'owner_address': owner_address
        }
    except Exception as e:
        print(f"Ошибка при получении данных коллекции: {e}")
        return None


async def get_nft_address_by_index(client: TonlibClient, collection_address: str, index: int):
    """Получает адрес NFT по индексу"""
    # Используем tonsdk для вычисления адреса напрямую
    try:
        collection = get_collection_instance(collection_address)
        nft_address = collection.get_nft_address_by_index(index)
        return nft_address.to_string(True, True, True, True)
    except Exception as e:
        print(f"Ошибка при вычислении адреса NFT #{index} через tonsdk: {e}")
        # Альтернативный способ: через get method контракта
        try:
            data = await client.raw_run_method(
                method='get_nft_address_by_index',
                stack_data=[{'type': 'int', 'value': str(index)}],
                address=collection_address
            )
            
            # Адрес возвращается как slice в bytes
            nft_address_slice = data['stack'][0][1]
            
            if 'bytes' in nft_address_slice:
                from tonsdk.boc import Cell, Slice
                import base64
                
                bytes_data = nft_address_slice['bytes']
                if isinstance(bytes_data, str):
                    bytes_data = base64.b64decode(bytes_data)
                
                # Создаем cell и читаем адрес
                cell = Cell.from_boc(bytes_data)[0]
                slice_obj = cell.begin_parse()
                nft_address = slice_obj.load_msg_addr()
                return nft_address.to_string(True, True, True, True)
            else:
                return str(nft_address_slice)
        except Exception as e2:
            print(f"Ошибка при получении адреса NFT #{index} через get method: {e2}")
            return None


async def get_nft_data(client: TonlibClient, nft_address: str):
    """Получает данные о NFT (владелец, контент)"""
    try:
        data = await client.raw_run_method(
            method='get_nft_data',
            stack_data=[],
            address=nft_address
        )
        
        # Парсим данные из стека
        init = int(data['stack'][0][1], 16) if 'stack' in data and len(data['stack']) > 0 else 0
        index = int(data['stack'][1][1], 16) if 'stack' in data and len(data['stack']) > 1 else 0
        
        owner_address = None
        individual_content = None
        
        if len(data['stack']) > 3:
            owner_address_data = data['stack'][3][1]
            if 'bytes' in owner_address_data:
                # Преобразуем bytes в адрес
                from tonsdk.boc import Cell, Slice
                import base64
                
                bytes_data = owner_address_data['bytes']
                if isinstance(bytes_data, str):
                    bytes_data = base64.b64decode(bytes_data)
                
                try:
                    cell = Cell.from_boc(bytes_data)[0]
                    slice_obj = cell.begin_parse()
                    owner_address = slice_obj.load_msg_addr().to_string(True, True, True, True)
                except:
                    # Если не получается распарсить, используем Address напрямую
                    try:
                        owner_address = Address(bytes_data).to_string(True, True, True, True)
                    except:
                        owner_address = bytes_data.hex() if isinstance(bytes_data, bytes) else str(bytes_data)
            elif isinstance(owner_address_data, str):
                owner_address = owner_address_data
        
        if len(data['stack']) > 4:
            individual_content = data['stack'][4][1]
        
        return {
            'init': init,
            'index': index,
            'owner_address': owner_address,
            'individual_content': individual_content
        }
    except Exception as e:
        print(f"Ошибка при получении данных NFT {nft_address}: {e}")
        import traceback
        traceback.print_exc()
        return None


async def main():
    """
    Основная функция для выполнения задания 1
    """
    print("\n" + "=" * 60)
    print("ЗАДАНИЕ 1: Создание NFT коллекции и добавление 3 NFT")
    print("=" * 60 + "\n")
    
    # ШАГ 1: Создание пустой коллекции
    collection, collection_address, client = await deploy_empty_collection()
    
    # ШАГ 2: Добавление 3 NFT с метаданными
    print("\n" + "=" * 60)
    print("ШАГ 2: Добавление 3 NFT с уникальными метаданными")
    print("=" * 60)
    
    # Пример: загрузка метаданных с GitHub
    # Замените на ваш репозиторий и пути к файлам
    github_repo = input("\nВведите URL репозитория GitHub (или нажмите Enter для использования примера): ").strip()
    if not github_repo:
        github_repo = "https://github.com/username/repo"  # Замените на ваш репозиторий
    
    # Пути к файлам метаданных на GitHub
    metadata_files = []
    for i in range(1, 4):
        file_path = input(f"Введите путь к метаданным NFT #{i} (например, metadata/nft{i}.json): ").strip()
        if not file_path:
            file_path = f"metadata/nft{i}.json"
        metadata_files.append(file_path)
    
    # Создаем URI для каждого NFT
    nft_uris = []
    for i, file_path in enumerate(metadata_files, 1):
        try:
            # Пытаемся загрузить метаданные для проверки
            metadata = load_metadata_from_github(github_repo, file_path)
            print(f"\nЗагружены метаданные для NFT #{i}:")
            print(f"  Название: {metadata.get('name', 'N/A')}")
            print(f"  Описание: {metadata.get('description', 'N/A')[:50]}...")
            
            uri = create_metadata_uri(github_repo, file_path)
            nft_uris.append(uri)
            print(f"  URI: {uri}")
        except Exception as e:
            print(f"Предупреждение: не удалось загрузить метаданные для NFT #{i}: {e}")
            # Используем прямой URI
            uri = create_metadata_uri(github_repo, file_path)
            nft_uris.append(uri)
    
    # Минтим 3 NFT
    for i, uri in enumerate(nft_uris, 0):
        print(f"\nМинт NFT #{i}...")
        await mint_nft_to_collection(collection_address, client, i, uri)
    
    print("\nОжидание подтверждения всех транзакций...")
    await asyncio.sleep(15)
    
    # ШАГ 3: Вывод информации о коллекции и каждом NFT
    print("\n" + "=" * 60)
    print("ШАГ 3: Информация о коллекции и NFT")
    print("=" * 60)
    
    # Информация о коллекции
    collection_data = await get_collection_data(client, collection_address)
    if collection_data:
        print(f"\nИнформация о коллекции:")
        print(f"  Адрес коллекции: {collection_address}")
        print(f"  Количество NFT: {collection_data['next_item_index']}")
        if collection_data['owner_address']:
            owner_addr = collection_data['owner_address']
            # Преобразуем адрес если нужно
            if isinstance(owner_addr, (bytes, str)):
                try:
                    from tonsdk.boc import Cell, Slice
                    import base64
                    if isinstance(owner_addr, str):
                        owner_addr = base64.b64decode(owner_addr)
                    cell = Cell.from_boc(owner_addr)[0]
                    slice_obj = cell.begin_parse()
                    owner_addr = slice_obj.load_msg_addr().to_string(True, True, True, True)
                except:
                    pass
            print(f"  Владелец коллекции: {owner_addr}")
    
    # Информация о каждом NFT
    print(f"\nИнформация о NFT:")
    for i in range(3):
        print(f"\n--- NFT #{i} ---")
        nft_address = await get_nft_address_by_index(client, collection_address, i)
        if nft_address:
            print(f"  Адрес NFT: {nft_address}")
            
            nft_data = await get_nft_data(client, nft_address)
            if nft_data:
                print(f"  Индекс: {nft_data['index']}")
                print(f"  Владелец: {nft_data['owner_address']}")
                print(f"  URI метаданных: {nft_uris[i]}")
                
                # Пытаемся загрузить и отобразить метаданные
                try:
                    metadata = load_metadata_from_github(github_repo, metadata_files[i])
                    print(f"  Метаданные:")
                    print(f"    Название: {metadata.get('name', 'N/A')}")
                    print(f"    Описание: {metadata.get('description', 'N/A')}")
                    if 'image' in metadata:
                        print(f"    Изображение: {metadata['image']}")
                    if 'attributes' in metadata:
                        print(f"    Атрибуты: {len(metadata['attributes'])} шт.")
                except Exception as e:
                    print(f"  Не удалось загрузить метаданные: {e}")
        else:
            print(f"  Не удалось получить адрес NFT #{i}")
    
    print("\n" + "=" * 60)
    print("Задание 1 завершено!")
    print("=" * 60)


if __name__ == '__main__':
    asyncio.get_event_loop().run_until_complete(main())

