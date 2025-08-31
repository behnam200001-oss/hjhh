import hashlib
import base58
import bech32
from Crypto.Hash import keccak
from coincurve import PrivateKey, PublicKey
from typing import Optional, Dict

def sha256(data: bytes) -> bytes:
    """Calculate SHA256 hash"""
    return hashlib.sha256(data).digest()

def ripemd160(data: bytes) -> bytes:
    """Calculate RIPEMD-160 hash"""
    h = hashlib.new('ripemd160')
    h.update(data)
    return h.digest()

def hash160(data: bytes) -> bytes:
    """Calculate RIPEMD-160 of SHA256"""
    return ripemd160(sha256(data))

def keccak256(data: bytes) -> bytes:
    """Calculate Keccak-256 hash"""
    k = keccak.new(digest_bits=256)
    k.update(data)
    return k.digest()

def private_key_to_public_key(private_key_bytes: bytes, compressed: bool = True) -> Optional[bytes]:
    """Convert private key to public key"""
    try:
        priv_key = PrivateKey(private_key_bytes)
        return priv_key.public_key.format(compressed=compressed)
    except Exception as e:
        print(f"Error converting private key to public key: {e}")
        return None

def public_key_to_address(public_key_bytes: bytes, addr_type: str = 'p2pkh') -> Optional[str]:
    """Convert public key to address with support for multiple types"""
    if addr_type == 'p2pkh':
        # Bitcoin P2PKH
        h160 = hash160(public_key_bytes)
        return base58.b58encode_check(b'\x00' + h160).decode()
    
    elif addr_type == 'p2sh':
        # Bitcoin P2SH
        h160 = hash160(public_key_bytes)
        return base58.b58encode_check(b'\x05' + h160).decode()
    
    elif addr_type == 'p2wpkh':
        # Bitcoin Native Segwit
        h160 = hash160(public_key_bytes)
        return bech32.encode('bc', 0, h160)
    
    elif addr_type == 'p2wsh':
        # Bitcoin Native Segwit Script
        h256 = sha256(public_key_bytes)
        return bech32.encode('bc', 0, h256)
    
    elif addr_type == 'p2tr':
        # Bitcoin Taproot
        # This is a simplified version - actual Taproot requires more complex computation
        h256 = sha256(public_key_bytes)
        return bech32.encode('bc', 1, h256)
    
    elif addr_type == 'evm':
        # EVM address
        if public_key_bytes[0] in [0x02, 0x03, 0x04]:
            public_key_bytes = public_key_bytes[1:]  # Remove prefix
        
        if len(public_key_bytes) == 64:
            # Extract Ethereum address from public key
            keccak_hash = keccak256(public_key_bytes)
            address = '0x' + keccak_hash[-20:].hex()
            return address
    
    return None

def private_key_to_wif(private_key_bytes: bytes, compressed: bool = True) -> str:
    """Convert private key to WIF format"""
    # Add main network prefix
    extended_key = b'\x80' + private_key_bytes
    
    # Add compression suffix if needed
    if compressed:
        extended_key += b'\x01'
    
    # Calculate checksum
    first_sha = sha256(extended_key)
    second_sha = sha256(first_sha)
    checksum = second_sha[:4]
    
    # Base58 encoding
    return base58.b58encode(extended_key + checksum).decode()

def generate_all_addresses(private_key: bytes) -> Dict[str, Optional[str]]:
    """Generate all possible addresses from a private key"""
    addresses = {}
    
    # Generate compressed and uncompressed public keys
    public_key_compressed = private_key_to_public_key(private_key, compressed=True)
    public_key_uncompressed = private_key_to_public_key(private_key, compressed=False)
    
    if public_key_compressed:
        # Bitcoin addresses from compressed public key
        addresses['p2pkh_compressed'] = public_key_to_address(public_key_compressed, 'p2pkh')
        addresses['p2sh_compressed'] = public_key_to_address(public_key_compressed, 'p2sh')
        addresses['p2wpkh_compressed'] = public_key_to_address(public_key_compressed, 'p2wpkh')
        addresses['p2wsh_compressed'] = public_key_to_address(public_key_compressed, 'p2wsh')
        addresses['p2tr_compressed'] = public_key_to_address(public_key_compressed, 'p2tr')
    
    if public_key_uncompressed:
        # Bitcoin addresses from uncompressed public key
        addresses['p2pkh_uncompressed'] = public_key_to_address(public_key_uncompressed, 'p2pkh')
        addresses['p2sh_uncompressed'] = public_key_to_address(public_key_uncompressed, 'p2sh')
        
        # EVM address (uses uncompressed public key)
        addresses['evm'] = public_key_to_address(public_key_uncompressed, 'evm')
    
    return addresses

def validate_address(address: str) -> bool:
    """Validate Bitcoin or EVM address"""
    if address.startswith('1') or address.startswith('3'):
        # Bitcoin Base58 addresses
        try:
            decoded = base58.b58decode_check(address)
            return len(decoded) == 21  # 1 byte prefix + 20 bytes hash
        except:
            return False
    
    elif address.startswith('bc1') or address.startswith('tb1'):
        # Bitcoin Bech32 addresses
        try:
            hrp, data = bech32.bech32_decode(address)
            return hrp in ['bc', 'tb'] and data is not None
        except:
            return False
    
    elif address.startswith('0x') and len(address) == 42:
        # EVM addresses with prefix
        try:
            bytes.fromhex(address[2:])
            return True
        except:
            return False
    
    elif len(address) == 40:
        # EVM addresses without prefix
        try:
            bytes.fromhex(address)
            return True
        except:
            return False
    
    return False