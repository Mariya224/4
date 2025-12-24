from tonsdk.boc import Cell, begin_cell
from tonsdk.utils import Address
from tonsdk.contract.token.nft import NFTCollection, NFTItem
from wallet import wallet_address


def create_collection_mint():
    """Создает NFT коллекцию"""
    royalty_base = 1000
    royalty_factor = 50  # 5%
    
    # Создаем пустую коллекцию
    collection = NFTCollection(
        owner_address=Address(wallet_address),
        royalty_address=Address(wallet_address),
        royalty_factor=royalty_factor,
        royalty_base=royalty_base,
        collection_content_uri="",  # Пустая коллекция
        nft_item_code_hex=NFTItem.code
    )
    
    return collection


def get_collection_instance(collection_address: str):
    """Создает экземпляр коллекции по адресу для вызова методов"""
    royalty_base = 1000
    royalty_factor = 50
    
    collection = NFTCollection(
        owner_address=Address(wallet_address),
        royalty_address=Address(wallet_address),
        royalty_factor=royalty_factor,
        royalty_base=royalty_base,
        collection_content_uri="",
        nft_item_code_hex=NFTItem.code
    )
    collection.address = Address(collection_address)
    return collection


def create_nft_mint(item_index: int, nft_content_uri: str):
    """Создает тело для минта одного NFT"""
    # op = 1 для минта одного NFT
    # query_id = 0
    # item_index: uint64
    # amount: Coins
    # nft_content: ^Cell
    
    nft_content = begin_cell().store_uint(0, 8).store_snake_string(nft_content_uri).end_cell()
    
    body = begin_cell()\
        .store_uint(1, 32)\
        .store_uint(0, 64)\
        .store_uint(item_index, 64)\
        .store_coins(0.04 * 10**9)\
        .store_ref(nft_content)\
        .end_cell()
    
    return body


def create_batch_nft_mint(items: list):
    """
    Создает тело для батч-минта нескольких NFT
    items: список кортежей (item_index, nft_content_uri)
    """
    # op = 2 для батч-минта
    # query_id = 0
    # deploy_list: ^Cell (словарь с item_index -> (amount, nft_content))
    
    from tonsdk.boc.dict import Dict
    
    deploy_dict = Dict(64, key_size=64)
    
    for item_index, nft_content_uri in items:
        nft_content = begin_cell().store_uint(0, 8).store_snake_string(nft_content_uri).end_cell()
        item_cell = begin_cell().store_coins(0.04 * 10**9).store_ref(nft_content).end_cell()
        deploy_dict.set(item_index, item_cell)
    
    body = begin_cell()\
        .store_uint(2, 32)\
        .store_uint(0, 64)\
        .store_ref(deploy_dict.serialize())\
        .end_cell()
    
    return body

