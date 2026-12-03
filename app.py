"""
Web GUI Server (Bagian F - Antarmuka Sistem Pencarian Ulasan E-Commerce).
Menjalankan Starlette + Uvicorn dengan REST API lengkap dan antarmuka web modern.

Cara menjalankan:
    python app.py
"""

from __future__ import annotations

import argparse
import threading
import webbrowser
from pathlib import Path
from typing import Any, Dict

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from search_engine import SearchEngine

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

engine = SearchEngine(data_dir=BASE_DIR)


async def _json_body(request: Request) -> Dict[str, Any]:
    try:
        data = await request.json()
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


async def homepage(request: Request) -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


async def lab_page(request: Request) -> FileResponse:
    return FileResponse(STATIC_DIR / "lab.html")


async def api_status(request: Request) -> JSONResponse:
    return JSONResponse(engine.get_status())


async def api_storefront(request: Request) -> JSONResponse:
    body = await _json_body(request)
    query = str(body.get("query", "")).strip()
    category = body.get("category") or "ALL"
    sort = str(body.get("sort", "relevance"))
    limit = max(1, min(60, int(body.get("limit", 24))))
    offset = max(0, int(body.get("offset", 0)))

    data = engine.search_storefront(
        query=query,
        category=category,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return JSONResponse(data)


async def api_search(request: Request) -> JSONResponse:
    body = await _json_body(request)
    query = str(body.get("query", "")).strip()
    config = str(body.get("config", "bm25"))
    compare = bool(body.get("compare", False))
    k = max(1, min(100, int(body.get("k", 10))))
    use_expansion = bool(body.get("use_expansion", False))
    w_sin = float(body.get("w_sin", 0.5))
    category = body.get("category") or None
    k1 = float(body.get("k1", 1.2))
    b = float(body.get("b", 0.75))
    mu = float(body.get("mu", 100.0))

    try:
        if compare:
            data = engine.compare_models(
                query=query,
                k=k,
                use_expansion=use_expansion,
                w_sin=w_sin,
                category=category,
                k1=k1,
                b=b,
                mu=mu,
            )
            return JSONResponse({"mode": "compare", **data})

        data = engine.search(
            query=query,
            config=config,
            k=k,
            use_expansion=use_expansion,
            w_sin=w_sin,
            category=category,
            k1=k1,
            b=b,
            mu=mu,
        )
        return JSONResponse({"mode": "single", **data})
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def api_explain(request: Request) -> JSONResponse:
    body = await _json_body(request)
    query = str(body.get("query", "")).strip()
    doc_id = str(body.get("doc_id", "")).strip()
    config = str(body.get("config", "bm25"))
    custom_weights = body.get("custom_weights")
    use_expansion = bool(body.get("use_expansion", False))
    w_sin = float(body.get("w_sin", 0.5))
    k1 = float(body.get("k1", 1.2))
    b = float(body.get("b", 0.75))
    mu = float(body.get("mu", 100.0))

    try:
        data = engine.explain(
            query=query,
            doc_id=doc_id,
            config=config,
            custom_weights=custom_weights,
            use_expansion=use_expansion,
            w_sin=w_sin,
            k1=k1,
            b=b,
            mu=mu,
        )
        return JSONResponse(data)
    except KeyError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def api_document(request: Request) -> JSONResponse:
    doc_id = request.path_params["doc_id"]
    try:
        return JSONResponse(engine.get_document(doc_id))
    except KeyError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)


async def api_rocchio(request: Request) -> JSONResponse:
    body = await _json_body(request)
    query = str(body.get("query", "")).strip()
    relevan = list(body.get("relevan") or [])
    tidak_relevan = list(body.get("tidak_relevan") or [])
    alpha = float(body.get("alpha", 1.0))
    beta = float(body.get("beta", 0.75))
    gamma = float(body.get("gamma", 0.15))
    n_expansi = int(body.get("n_expansi", 10))
    config = str(body.get("config", "bm25"))
    k = max(1, min(100, int(body.get("k", 10))))
    k1 = float(body.get("k1", 1.2))
    b = float(body.get("b", 0.75))
    mu = float(body.get("mu", 100.0))

    if not query:
        return JSONResponse({"error": "Query tidak boleh kosong."}, status_code=400)
    if not relevan and not tidak_relevan:
        return JSONResponse(
            {"error": "Pilih minimal satu dokumen relevan atau tidak relevan terlebih dahulu."},
            status_code=400,
        )

    data = engine.run_rocchio(
        query=query,
        relevan=relevan,
        tidak_relevan=tidak_relevan,
        alpha=alpha,
        beta=beta,
        gamma=gamma,
        n_expansi=n_expansi,
        config=config,
        k=k,
        k1=k1,
        b=b,
        mu=mu,
    )
    return JSONResponse(data)


async def api_posting_list(request: Request) -> JSONResponse:
    term = request.query_params.get("term", "").strip()
    index_type = request.query_params.get("index", "custom")
    auto_analyze = request.query_params.get("analyze", "true").lower() != "false"
    limit = max(1, min(200, int(request.query_params.get("limit", "50"))))

    if not term:
        return JSONResponse({"error": "Parameter 'term' wajib diisi."}, status_code=400)

    try:
        return JSONResponse(
            engine.get_posting_list(
                term=term, index_type=index_type, auto_analyze=auto_analyze, limit=limit
            )
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def api_preprocess(request: Request) -> JSONResponse:
    body = await _json_body(request)
    text = str(body.get("text", ""))
    return JSONResponse(engine.inspect_preprocessing(text))


async def api_synonyms(request: Request) -> JSONResponse:
    return JSONResponse({"items": engine.synonym_table})


async def api_evaluation(request: Request) -> JSONResponse:
    return JSONResponse(engine.get_evaluation_overview())


async def api_evaluation_live(request: Request) -> JSONResponse:
    body = await _json_body(request)
    include_expansion = bool(body.get("include_expansion", False))
    w_sin = float(body.get("w_sin", 0.5))
    k1 = float(body.get("k1", 1.2))
    b = float(body.get("b", 0.75))
    mu = float(body.get("mu", 100.0))

    try:
        return JSONResponse(
            engine.evaluate_live(
                include_expansion=include_expansion, w_sin=w_sin, k1=k1, b=b, mu=mu
            )
        )
    except RuntimeError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def api_evaluation_audit(request: Request) -> JSONResponse:
    qid = request.query_params.get("qid", "Q01").strip()
    config = request.query_params.get("config", "bm25").strip()
    use_expansion = request.query_params.get("use_expansion", "false").lower() == "true"
    w_sin = float(request.query_params.get("w_sin", "0.5"))

    try:
        return JSONResponse(
            engine.audit_query_ranks(
                qid=qid, config=config, use_expansion=use_expansion, w_sin=w_sin
            )
        )
    except (KeyError, ValueError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def api_backend_switch(request: Request) -> JSONResponse:
    body = await _json_body(request)
    mode = str(body.get("mode", "auto"))
    try:
        return JSONResponse(engine.set_backend_preference(mode))
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def api_es_reindex(request: Request) -> JSONResponse:
    body = await _json_body(request)
    k1 = float(body.get("k1", 1.2))
    b = float(body.get("b", 0.75))
    mu = float(body.get("mu", 100.0))
    try:
        result = engine.index_to_elasticsearch(k1=k1, b=b, mu=mu)
        return JSONResponse({**result, "status_info": engine.get_status()})
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)


routes = [
    Route("/", lab_page),
    Route("/lab", lab_page),
    Route("/katalog", homepage),
    Route("/api/status", api_status, methods=["GET"]),
    Route("/api/storefront", api_storefront, methods=["POST"]),
    Route("/api/search", api_search, methods=["POST"]),
    Route("/api/explain", api_explain, methods=["POST"]),
    Route("/api/document/{doc_id}", api_document, methods=["GET"]),
    Route("/api/rocchio", api_rocchio, methods=["POST"]),
    Route("/api/posting-list", api_posting_list, methods=["GET"]),
    Route("/api/preprocess", api_preprocess, methods=["POST"]),
    Route("/api/synonyms", api_synonyms, methods=["GET"]),
    Route("/api/evaluation", api_evaluation, methods=["GET"]),
    Route("/api/evaluation/live", api_evaluation_live, methods=["POST"]),
    Route("/api/evaluation/audit", api_evaluation_audit, methods=["GET"]),
    Route("/api/backend/switch", api_backend_switch, methods=["POST"]),
    Route("/api/es/reindex", api_es_reindex, methods=["POST"]),
    Mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static"),
]

app = Starlette(routes=routes)


def main() -> None:
    parser = argparse.ArgumentParser(description="GUI Sistem Pencarian Ulasan E-Commerce")
    parser.add_argument("--host", default="127.0.0.1", help="Host bind server")
    parser.add_argument("--port", type=int, default=8000, help="Port server")
    parser.add_argument("--no-browser", action="store_true", help="Jangan buka browser otomatis")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    print(f"Menjalankan GUI Sistem Pencarian di {url}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
