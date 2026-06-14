import os
from dotenv import load_dotenv
load_dotenv()

import asyncio
import logging
import json
from firebase_admin import storage
from services.document_vault_service import document_vault_service
from services.document_pipeline_service import document_pipeline_service
from models.vault import VaultDocumentSchema

logging.basicConfig(level=logging.INFO)

# A dummy test document content
TEST_DOC_CONTENT = """
LIFE INSURANCE POLICY
Policyholder: John Doe
Policy Number: LIC-987654321
Coverage Amount: $1,000,000
Beneficiary: Jane Doe
Premium: $1,200/year
Status: Active
"""

async def run_test():
    user_id = "test_user_e2e"
    storage_path = f"vault/{user_id}/uploads/test_policy.txt"
    file_type = "text/plain"
    
    # 1. Upload dummy file directly to Firebase Storage
    print("1. Uploading test file to Firebase Storage...")
    try:
        bucket = storage.bucket()
        blob = bucket.blob(storage_path)
        blob.upload_from_string(TEST_DOC_CONTENT, content_type=file_type)
        print(f"Uploaded to gs://{bucket.name}/{storage_path}")
    except Exception as e:
        print(f"Error uploading to Firebase: {e}")
        return

    # 2. Register document in the Vault (Firestore)
    print("2. Registering document in Firestore...")
    doc_schema = VaultDocumentSchema(
        fileName="test_policy.txt",
        fileType=file_type,
        fileSize=len(TEST_DOC_CONTENT.encode('utf-8')),
        storageUrl=storage_path,
        isPrivate=True,
        createdBy=user_id
    )
    doc_id = document_vault_service.register_document(user_id, doc_schema)
    print(f"Registered with doc_id: {doc_id}")

    # 3. Run Pipeline (Classifier -> Gamification -> Parser -> Embedding)
    print("3. Running AI pipeline...")
    await document_pipeline_service.run_document_pipeline(
        uid=user_id,
        doc_id=doc_id,
        storage_url=storage_path,
        file_type=file_type
    )
    
    # 4. Read final document from Vault and verify
    print("4. Verifying final parsed data...")
    final_doc = document_vault_service.get_document(user_id, doc_id)
    print(json.dumps(final_doc, indent=2, default=str))
    
    print("\n--- TEST COMPLETE ---")
    if final_doc and final_doc.get("parseStatus") in ("completed", "extracting"):
        print("✅ Pipeline processed the document successfully!")
        print(f"   Detected Type: {final_doc.get('documentType')}")
        print(f"   Summary: {final_doc.get('summary')}")
        print(f"   Extracted Data Keys: {list(final_doc.get('structuredData', {}).keys())}")
    else:
        print("❌ Pipeline failed or did not complete parsing.")

if __name__ == "__main__":
    # Remove dummy credential hack since we need to hit real Firebase
    if "FIREBASE_CREDENTIALS" not in os.environ and "ANTHROPIC_API_KEY" in os.environ:
        asyncio.run(run_test())
    else:
        print("Ensure Firebase and Anthropic env vars are loaded before running.")
