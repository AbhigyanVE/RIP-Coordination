# One entry point: python main.py
# Starts the BDM portal on 8002. If nothing is running on 8001 (the real CAM portal),
# it also starts mock_cam on 8001 so the BDM portal has something to talk to.
# Add --auto-raise to let the dummy BDMs raise hands once both are up.
import asyncio, socket, sys, threading, time
import uvicorn

def port_in_use(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0

def auto_raise_later():
    time.sleep(3)
    import auto_raise  # runs on import

async def main():
    servers = [uvicorn.Server(uvicorn.Config("app:app", host="127.0.0.1", port=8002))]
    if port_in_use(8001):
        print("CAM portal already running on 8001, using it.")
    else:
        print("Nothing on 8001, starting mock CAM portal there.")
        servers.append(uvicorn.Server(uvicorn.Config("mock_cam:app", host="127.0.0.1", port=8001)))
    if "--auto-raise" in sys.argv:
        threading.Thread(target=auto_raise_later, daemon=True).start()
    print("BDM portal: http://localhost:8002")
    await asyncio.gather(*(s.serve() for s in servers))

if __name__ == "__main__":
    asyncio.run(main())