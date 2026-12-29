#!/usr/bin/env python3
"""
Zoho Attachment Bridge — Delete CLI.

Deletes a single, explicitly identified document from a Zoho record.
Never deletes "the" attachment by record ID alone: a document_id is
mandatory, and the deletion is verified by re-reading the record
afterwards to confirm the document is actually gone.

Usage:
    python3 scripts/zoho_delete.py \
        --app books \
        --target bill-document \
        --bill-id <bill_id> \
        --document-id <document_id> \
        [--organization-id 12345678] \
        [--profile client_a]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from bridge import (
    delete_books_bill_document,
    load_env,
    refresh_access_token,
    validate_zoho_id,
    verify_books_bill_document_deleted,
)


def parse_args(args=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Delete a single explicitly identified document from a Zoho "
            "record and verify removal by re-reading the record."
        )
    )
    parser.add_argument(
        "--app",
        required=True,
        choices=["books"],
        help="Target Zoho application (books)",
    )
    parser.add_argument(
        "--target",
        required=True,
        choices=["bill-document"],
        help="Target entity type (books: bill-document)",
    )
    parser.add_argument(
        "--bill-id",
        required=True,
        help="Zoho Books bill ID that owns the document",
    )
    parser.add_argument(
        "--document-id",
        required=True,
        help="Exact document_id to delete, as listed on GET bill.documents[]",
    )
    parser.add_argument(
        "--organization-id",
        required=False,
        default=None,
        help="Zoho Books organization ID (defaults to ZOHO_BRIDGE_BOOKS_ORG_ID)",
    )
    parser.add_argument(
        "--profile",
        required=False,
        default=None,
        help="Named configuration profile (e.g. 'acme' -> ZOHO_BRIDGE_ACME_*)",
    )
    return parser.parse_args(args)


def main(cli_args=None) -> int:
    args = parse_args(cli_args)

    try:
        bill_id = validate_zoho_id(args.bill_id, "bill ID")
        document_id = validate_zoho_id(args.document_id, "document ID")
    except ValueError as exc:
        print(f"Validation error: {exc}", file=sys.stderr)
        return 1

    try:
        config = load_env(profile=args.profile)
    except Exception as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    org_id = args.organization_id or config.get("books_org_id")
    if not org_id:
        print(
            "Error: Organization ID is required. "
            "Pass --organization-id or set ZOHO_BRIDGE_BOOKS_ORG_ID.",
            file=sys.stderr,
        )
        return 1

    dc = config["dc"]
    print(f"Authenticating via Self Client (DC: {dc})...")
    try:
        access_token = refresh_access_token(
            client_id=config["client_id"],
            client_secret=config["client_secret"],
            refresh_token=config["refresh_token"],
            dc=dc,
        )
    except Exception as exc:
        print(f"Authentication failed: {exc}", file=sys.stderr)
        return 1

    print(
        f"Deleting document {document_id} from bill {bill_id} "
        f"(organization {org_id})..."
    )
    try:
        delete_books_bill_document(
            dc=dc,
            access_token=access_token,
            organization_id=org_id,
            bill_id=bill_id,
            document_id=document_id,
        )
    except Exception as exc:
        print(f"Delete request failed: {exc}", file=sys.stderr)
        return 1

    print("Delete request accepted. Verifying removal via re-read...")
    ok, message = verify_books_bill_document_deleted(
        dc=dc,
        access_token=access_token,
        organization_id=org_id,
        bill_id=bill_id,
        document_id=document_id,
    )
    if ok:
        print(f"SUCCESS: {message}")
        return 0

    print(f"FAILURE: {message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
