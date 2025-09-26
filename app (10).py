import streamlit as st
import hashlib
import json
import time
from dataclasses import dataclass
from typing import List, Dict, Any
import os

@dataclass
class CertificateTx:
    student_name: str
    branch: str
    university: str
    issued_at: float
    issuer: str = "University Office"
    uid: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "student_name": self.student_name,
            "branch": self.branch,
            "university": self.university,
            "issued_at": self.issued_at,
            "issuer": self.issuer,
            "uid": self.uid,
        }

class Block:
    def __init__(self, index: int, transactions: List[CertificateTx], timestamp: float, previous_hash: str = ""):
        self.index = index
        self.transactions = transactions
        self.timestamp = timestamp
        self.previous_hash = previous_hash
        self.nonce = 0
        self.hash = self.calculate_hash()

    def calculate_hash(self) -> str:
        tx_str = json.dumps([tx.to_dict() for tx in self.transactions], sort_keys=True)
        to_hash = f"{self.index}{self.previous_hash}{self.timestamp}{tx_str}{self.nonce}"
        return hashlib.sha256(to_hash.encode()).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "transactions": [tx.to_dict() for tx in self.transactions],
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "hash": self.hash,
        }

class Blockchain:
    def __init__(self):
        self.chain: List[Block] = []
        self.create_genesis_block()

    def create_genesis_block(self):
        if len(self.chain) == 0:
            genesis = Block(0, [], time.time(), "0")
            genesis.hash = genesis.calculate_hash()
            self.chain.append(genesis)

    @property
    def latest_block(self) -> Block:
        return self.chain[-1]

    def add_certificate_and_create_block(self, tx: CertificateTx) -> Block:
        raw_id = f"{tx.student_name}{tx.branch}{tx.university}{tx.issued_at}"
        tx.uid = hashlib.sha256(raw_id.encode()).hexdigest()[:10]  # short UID (10 chars)
        new_block = Block(self.latest_block.index + 1, [tx], time.time(), self.latest_block.hash)
        new_block.hash = new_block.calculate_hash()
        self.chain.append(new_block)
        return new_block

    def is_chain_valid(self) -> bool:
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]
            if current.hash != current.calculate_hash():
                return False
            if current.previous_hash != previous.hash:
                return False
        return True

    def find_by_name(self, name_query: str) -> List[Dict[str, Any]]:
        results = []
        for block in self.chain:
            for tx in block.transactions:
                if name_query.strip().lower() == tx.student_name.lower():
                    results.append(self._make_result(block, tx))
        return results

    def find_by_uid(self, uid: str) -> List[Dict[str, Any]]:
        results = []
        for block in self.chain:
            for tx in block.transactions:
                if tx.uid == uid.strip():
                    results.append(self._make_result(block, tx))
        return results

    def _make_result(self, block: Block, tx: CertificateTx) -> Dict[str, Any]:
        return {
            "block_index": block.index,
            "block_hash": block.hash,
            "previous_hash": block.previous_hash,
            "timestamp": block.timestamp,
            "transaction": tx.to_dict(),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {"chain": [b.to_dict() for b in self.chain]}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]):
        bc = cls()
        bc.chain = []
        for bdata in data.get("chain", []):
            txs = [CertificateTx(**tx) for tx in bdata.get("transactions", [])]
            block = Block(bdata["index"], txs, bdata["timestamp"], bdata["previous_hash"])
            block.nonce = bdata.get("nonce", 0)
            block.hash = bdata.get("hash", block.calculate_hash())
            bc.chain.append(block)
        return bc

STORAGE_FILE = "blockchain_data.json"

def save_blockchain(bc: Blockchain, filename: str = STORAGE_FILE):
    with open(filename, "w") as f:
        json.dump(bc.to_dict(), f, indent=2)

def load_blockchain(filename: str = STORAGE_FILE) -> Blockchain:
    if os.path.exists(filename):
        with open(filename, "r") as f:
            data = json.load(f)
            return Blockchain.from_dict(data)
    return Blockchain()

st.set_page_config(page_title="Certificate Blockchain with UID", layout="wide")
st.title("🎓 Blockchain-based Student Certificate Verification (UID enabled)")
st.markdown(
    """Certificates are now issued with a **unique UID** (10-char hash).  
Verification can be done **by exact student name** or **by UID** (recommended)."""
)

if "blockchain" not in st.session_state:
    try:
        st.session_state.blockchain = load_blockchain()
        if os.path.exists(STORAGE_FILE):
            st.success("Loaded blockchain from disk.")
        else:
            st.info("Initialized new blockchain (genesis block created).")
    except Exception as e:
        st.session_state.blockchain = Blockchain()
        st.error(f"Failed to load blockchain file: {e}")

bc: Blockchain = st.session_state.blockchain

with st.sidebar:
    st.header("Controls")
    if st.button("Save blockchain to disk"):
        save_blockchain(bc)
        st.success(f"Blockchain saved to {STORAGE_FILE}.")
    if st.button("Validate chain"):
        valid = bc.is_chain_valid()
        st.success("Chain is valid ✅" if valid else "Chain is INVALID ❌")
    if st.button("Reset blockchain (clear file & memory)"):
        if os.path.exists(STORAGE_FILE):
            os.remove(STORAGE_FILE)
        st.session_state.blockchain = Blockchain()
        st.experimental_rerun()

col1, col2 = st.columns([2, 3])

with col1:
    st.subheader("Issue a certificate")
    with st.form("issue_form"):
        student_name = st.text_input("Student full name", max_chars=100)
        branch = st.text_input("Branch / Department", max_chars=100)
        university = st.text_input("University / Institute", value="Your University")
        issuer = st.text_input("Issuer (office or person)", value="University Office")
        submitted = st.form_submit_button("Issue certificate")

    if submitted:
        if not student_name.strip() or not branch.strip() or not university.strip():
            st.error("Please fill student name, branch, and university.")
        else:
            tx = CertificateTx(student_name=student_name.strip(), branch=branch.strip(), university=university.strip(), issued_at=time.time(), issuer=issuer.strip())
            new_block = bc.add_certificate_and_create_block(tx)
            save_blockchain(bc)
            st.success(f"Certificate issued in Block #{new_block.index} — UID: `{tx.uid}`")
            st.info("Use UID for reliable verification.")

    st.markdown("---")
    st.subheader("Search / Verify certificate")
    search_mode = st.radio("Search by:", ["UID", "Student Name (exact match)"])
    query = st.text_input("Enter search value")
    if st.button("Search"):
        if not query.strip():
            st.error("Enter a search value.")
        else:
            if search_mode == "UID":
                results = bc.find_by_uid(query)
            else:
                results = bc.find_by_name(query)
            if not results:
                st.warning("No certificates found.")
            else:
                st.success(f"Found {len(results)} certificate(s).")
                for r in results:
                    with st.expander(f"Block {r['block_index']} — UID: {r['transaction']['uid']} — {r['transaction']['student_name']}"):
                        st.json(r)

with col2:
    st.subheader("Blockchain Explorer")
    st.write(f"Chain length: **{len(bc.chain)}**")

    for block in reversed(bc.chain):
        with st.expander(f"Block #{block.index} — Hash: {block.hash[:12]}... — Tx: {len(block.transactions)}"):
            st.write(f"**Index:** {block.index}")
            st.write(f"**Timestamp:** {time.ctime(block.timestamp)}")
            st.write(f"**Previous hash:** {block.previous_hash}")
            st.write("**Certificates:**")
            if block.transactions:
                for tx in block.transactions:
                    st.markdown(f"- **{tx.student_name}** — {tx.branch} — {tx.university} — Issuer: {tx.issuer} — UID: `{tx.uid}` — Issued at: {time.ctime(tx.issued_at)}")
            else:
                st.info("No certificates in this block (genesis).")

    st.markdown("---")
    st.subheader("Download / Export")
    bc_json = json.dumps(bc.to_dict(), indent=2)
    st.download_button("Download blockchain JSON", data=bc_json, file_name="blockchain_data.json", mime="application/json")

st.markdown("---")
st.caption("Each certificate has a **unique UID**. Use this UID for precise verification.")
save_blockchain(bc)
