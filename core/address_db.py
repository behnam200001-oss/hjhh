import mmap
import bisect
import numpy as np
from pathlib import Path
import base58
import bech32
import re
from typing import List, Dict, Set, Optional, Tuple

class AddressDatabase:
    def __init__(self, address_file: str, search_types: str = 'all', 
                 bitcoin_search: bool = True, evm_search: bool = True):
        self.address_file = address_file
        self.search_types = search_types
        self.bitcoin_search = bitcoin_search
        self.evm_search = evm_search
        
        self.addresses = []
        self.hashes = []
        self.address_types = []
        self.sorted_hashes = None
        
        self._load_addresses()
    
    def _load_addresses(self):
        """Load addresses from file with improved format detection"""
        print(f"Loading addresses from {self.address_file}...")
        
        try:
            with open(self.address_file, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    
                    # Process line (format: address or address:type)
                    if ':' in line:
                        parts = line.split(':', 1)
                        address = parts[0].strip()
                        addr_type = parts[1].strip().lower() if len(parts) > 1 else None
                    else:
                        address = line.strip()
                        addr_type = None
                    
                    # Detect address type if not specified
                    if addr_type is None:
                        addr_type = self._detect_address_type(address)
                    
                    # Check if we should process this address type
                    if not self._should_process_type(addr_type):
                        continue
                    
                    # Hash address
                    hash_bytes = self._address_to_hash(address, addr_type)
                    if hash_bytes is not None:
                        self.addresses.append(address)
                        self.hashes.append(hash_bytes)
                        self.address_types.append(addr_type)
                    else:
                        print(f"Warning: Could not process address on line {line_num}: {address}")
            
            # Sort for binary search
            self._sort_hashes()
            print(f"{len(self.addresses)} addresses loaded and sorted")
            
        except FileNotFoundError:
            print(f"Error: Address file {self.address_file} not found")
            raise
        except Exception as e:
            print(f"Unexpected error loading addresses: {e}")
            raise
    
    def _should_process_type(self, addr_type: str) -> bool:
        """Check if we should process this address type based on search settings"""
        if self.search_types != 'all' and addr_type != self.search_types:
            return False
            
        if addr_type in ['p2pkh', 'p2sh', 'p2wpkh', 'p2wsh', 'p2tr'] and not self.bitcoin_search:
            return False
            
        if addr_type == 'evm' and not self.evm_search:
            return False
            
        return True
    
    def _detect_address_type(self, address: str) -> str:
        """Auto-detect address type with improved detection"""
        # Remove any extra whitespace or invalid characters
        address = address.strip()
        
        # Bitcoin addresses
        if address.startswith('1'):
            return 'p2pkh'
        elif address.startswith('3'):
            return 'p2sh'
        elif address.startswith('bc1') or address.startswith('tb1'):
            # Bech32 addresses - detect specific type
            if len(address) <= 42:
                return 'p2wpkh'  # SegWit v0 native (P2WPKH)
            elif len(address) <= 62:
                return 'p2wsh'   # SegWit v0 native (P2WSH)
            else:
                return 'p2tr'    # Taproot (P2TR)
        # EVM addresses
        elif (address.startswith('0x') and len(address) == 42) or (len(address) == 40 and all(c in '0123456789abcdefABCDEF' for c in address)):
            return 'evm'
        else:
            # Try to detect based on pattern
            if re.match(r'^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$', address):
                return 'p2pkh'  # Legacy Bitcoin
            elif re.match(r'^[LM][a-km-zA-HJ-NP-Z1-9]{25,34}$', address):
                return 'p2pkh'  # Possibly Litecoin, but we'll handle as p2pkh
            else:
                return 'unknown'
    
    def _address_to_hash(self, address: str, addr_type: str) -> Optional[bytes]:
        """Convert address to binary hash with improved error handling"""
        try:
            if addr_type in ['p2pkh', 'p2sh']:
                # Bitcoin Base58 addresses
                decoded = base58.b58decode_check(address)
                if len(decoded) == 21:  # 1 byte prefix + 20 bytes hash
                    return decoded[1:]  # Remove prefix
                else:
                    print(f"Invalid Base58 address: {address}")
                    return None
                    
            elif addr_type in ['p2wpkh', 'p2wsh', 'p2tr']:
                # Bitcoin Bech32 addresses
                hrp, data = bech32.bech32_decode(address)
                if hrp and data:
                    # Convert from 5-bit array to 8-bit array
                    decoded = bech32.convertbits(data, 5, 8, False)
                    if decoded and len(decoded) > 1:
                        return bytes(decoded[1:])  # Remove version byte
                    else:
                        print(f"Invalid Bech32 address: {address}")
                        return None
                else:
                    print(f"Invalid Bech32 address: {address}")
                    return None
                
            elif addr_type == 'evm':
                # EVM addresses (remove 0x if present)
                if address.startswith('0x'):
                    address = address[2:]
                if len(address) == 40 and all(c in '0123456789abcdefABCDEF' for c in address):
                    return bytes.fromhex(address.lower())
                else:
                    print(f"Invalid EVM address: {address}")
                    return None
                
        except Exception as e:
            print(f"Error processing address {address}: {e}")
        
        return None
    
    def _sort_hashes(self):
        """Sort hashes for fast search with improved error handling"""
        if not self.hashes:
            return
        
        # Filter hashes with valid length (20 or 32 bytes)
        valid_hashes = []
        valid_indices = []
        for i, h in enumerate(self.hashes):
            if len(h) in [20, 32]:  # Standard address hash lengths
                valid_hashes.append(h)
                valid_indices.append(i)
        
        # Update lists with valid hashes
        self.hashes = valid_hashes
        self.addresses = [self.addresses[i] for i in valid_indices]
        self.address_types = [self.address_types[i] for i in valid_indices]
        
        print(f"{len(self.hashes)} valid addresses remaining")
        
        # Convert to numpy array for better performance
        if self.hashes:
            # Create array with fixed dimensions
            max_len = max(len(h) for h in self.hashes)
            hash_array = np.zeros((len(self.hashes), max_len), dtype=np.uint8)
            
            for i, h in enumerate(self.hashes):
                hash_array[i, :len(h)] = list(h)
            
            # Sort by all columns
            self.sorted_hashes = hash_array
            self.sorted_indices = np.lexsort(hash_array.T[::-1])
            self.sorted_hashes = hash_array[self.sorted_indices]
    
    def check_hash(self, target_hash: bytes) -> int:
        """Check if hash exists in database"""
        if self.sorted_hashes is None or len(self.sorted_hashes) == 0:
            return -1
        
        # Convert target hash to suitable format for comparison
        target_len = len(target_hash)
        if target_len not in [20, 32]:
            return -1
        
        # Create target array with same dimensions as stored hashes
        target_array = np.zeros(self.sorted_hashes.shape[1], dtype=np.uint8)
        target_array[:target_len] = list(target_hash)
        
        # Binary search
        idx = bisect.bisect_left(self.sorted_hashes, target_array)
        
        if idx < len(self.sorted_hashes) and np.array_equal(
            self.sorted_hashes[idx, :target_len], 
            np.frombuffer(target_hash, dtype=np.uint8)
        ):
            return self.sorted_indices[idx]  # Return original index
        return -1
    
    def get_address(self, index: int) -> Tuple[Optional[str], Optional[str]]:
        """Get address by index"""
        if 0 <= index < len(self.addresses):
            return self.addresses[index], self.address_types[index]
        return None, None
    
    def get_count(self) -> int:
        """Get number of loaded addresses"""
        return len(self.addresses)
    
    def get_hash_array(self) -> np.ndarray:
        """Get all hashes as numpy array"""
        return self.sorted_hashes if self.sorted_hashes is not None else np.array([])
    
    def get_address_type(self, index: int) -> str:
        """Get address type by index"""
        if 0 <= index < len(self.address_types):
            return self.address_types[index]
        return 'unknown'
    
    def get_hash_length(self, index: int) -> int:
        """Get hash length by index"""
        if 0 <= index < len(self.hashes):
            return len(self.hashes[index])
        return 0