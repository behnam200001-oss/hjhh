import re
from typing import Optional

def validate_address(address: str) -> bool:
    """Validate Bitcoin or EVM address with improved detection"""
    address = address.strip()
    
    # Bitcoin addresses
    if address.startswith('1') or address.startswith('3'):
        # Bitcoin Base58 addresses (P2PKH and P2SH)
        if not re.match(r'^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$', address):
            return False
        return True
    
    elif address.startswith('bc1') or address.startswith('tb1'):
        # Bitcoin Bech32 addresses (SegWit and Taproot)
        if not (len(address) >= 42 and len(address) <= 62):
            return False
        
        # Basic pattern check (more thorough validation would require decoding)
        if not re.match(r'^(bc1|tb1)[ac-hj-np-z02-9]+$', address.lower()):
            return False
        return True
    
    elif address.startswith('0x') and len(address) == 42:
        # EVM addresses with 0x prefix
        if not all(c in '0123456789abcdefABCDEF' for c in address[2:]):
            return False
        return True
    
    elif len(address) == 40:
        # EVM addresses without 0x prefix
        if not all(c in '0123456789abcdefABCDEF' for c in address):
            return False
        return True
    
    return False

def normalize_address(address: str) -> Optional[str]:
    """Normalize address to standard format"""
    if not validate_address(address):
        return None
    
    # For EVM addresses, ensure lowercase and 0x prefix
    if (address.startswith('0x') and len(address) == 42) or len(address) == 40:
        # Remove 0x if present, convert to lowercase, then add 0x
        clean_addr = address[2:] if address.startswith('0x') else address
        return '0x' + clean_addr.lower()
    
    # For Bitcoin addresses, just return as is
    return address

def detect_address_type(address: str) -> str:
    """Detect address type with improved accuracy"""
    address = address.strip()
    
    if address.startswith('1'):
        return 'p2pkh'
    elif address.startswith('3'):
        return 'p2sh'
    elif address.startswith('bc1') or address.startswith('tb1'):
        # Bech32 addresses - detect specific type based on length
        if len(address) <= 42:
            return 'p2wpkh'  # SegWit v0 native (P2WPKH)
        elif len(address) <= 62:
            return 'p2wsh'   # SegWit v0 native (P2WSH)
        else:
            return 'p2tr'    # Taproot (P2TR)
    elif (address.startswith('0x') and len(address) == 42) or (len(address) == 40 and all(c in '0123456789abcdefABCDEF' for c in address)):
        return 'evm'
    else:
        # Try to detect based on pattern
        if re.match(r'^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$', address):
            return 'p2pkh'
        elif re.match(r'^[LM][a-km-zA-HJ-NP-Z1-9]{25,34}$', address):
            return 'p2pkh'  # Litecoin, but we'll handle as p2pkh
        else:
            return 'unknown'

def is_bitcoin_address(address: str) -> bool:
    """Check if address is a Bitcoin address"""
    addr_type = detect_address_type(address)
    return addr_type in ['p2pkh', 'p2sh', 'p2wpkh', 'p2wsh', 'p2tr']

def is_evm_address(address: str) -> bool:
    """Check if address is an EVM address"""
    addr_type = detect_address_type(address)
    return addr_type == 'evm'