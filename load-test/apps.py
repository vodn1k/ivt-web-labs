"""Three local frameworks with identical Colab CPU work and offloading."""
import asyncio
import argparse
from fastapi import FastAPI
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from aiohttp import web

ITERATIONS = 10_000_000
EXPECTED = 49_999_995_000_000

def cpu_intensive_task():
    """Perform exactly the explicit Python loop used in the source Colab."""
    total = 0
    for i in range(ITERATIONS):
        total += i
    return total

async def payload(fixed=False):
    """Compute the same answer directly or in asyncio's thread executor."""
    result = await asyncio.to_thread(cpu_intensive_task) if fixed else cpu_intensive_task()
    return {'message': f'CPU task completed with result: {result}' + (' without blocking the event loop!' if fixed else '')}

fastapi_app = FastAPI()
@fastapi_app.get('/')
async def fast_health():
    return {'Hello':'World'}
@fastapi_app.get('/high_cpu_endpoint')
async def fast_cpu():
    return await payload()
@fastapi_app.get('/high_cpu_endpoint_fixed')
async def fast_fixed():
    return await payload(True)

async def star_health(request):return JSONResponse({'Hello':'World'})
async def star_cpu(request):return JSONResponse(await payload())
async def star_fixed(request):return JSONResponse(await payload(True))
starlette_app=Starlette(routes=[Route('/',star_health),Route('/high_cpu_endpoint',star_cpu),Route('/high_cpu_endpoint_fixed',star_fixed)])

async def aio_health(request):return web.json_response({'Hello':'World'})
async def aio_cpu(request):return web.json_response(await payload())
async def aio_fixed(request):return web.json_response(await payload(True))
def aio_app():
    app=web.Application();app.add_routes([web.get('/',aio_health),web.get('/high_cpu_endpoint',aio_cpu),web.get('/high_cpu_endpoint_fixed',aio_fixed)]);return app

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('framework',choices=['fastapi','starlette','aiohttp']);parser.add_argument('--port',type=int,default=18810);args=parser.parse_args()
    if args.framework=='aiohttp':web.run_app(aio_app(),host='127.0.0.1',port=args.port,access_log=None)
    else:
        import uvicorn
        uvicorn.run(fastapi_app if args.framework=='fastapi' else starlette_app,host='127.0.0.1',port=args.port,workers=1,access_log=False,log_level='warning',loop='asyncio',http='h11')
