# =================================================================================================
# Contributing Authors:     Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Email Addresses:          daniel.keetam@uky.edu, brenna.lambert@uky.edu, dmmc271@uky.edu
# Date:                     11/30/2026
# Purpose:                  Multithreaded TCP server that pairs two Pong clients, sends initial
#                           screen/paddle settings, and relays real-time game state updates.
# Misc:                     Uses newline-delimited messages to prevent TCP packet coalescing.
# =================================================================================================

import socket
import threading

HOST = "0.0.0.0"
PORT = 5001
SCREENWIDTH = 640
SCREENHEIGHT = 480

# Shared synchronization primitives and client registry
both_connected = threading.Event()
state_lock = threading.Lock()
clients: dict[str, socket.socket] = {}


# =================================================================================================
# Author:                   Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Purpose:                  Handle an individual client's connection, wait for both players,
#                           send initial setup info, and relay game state updates to the opponent.
# Pre:                      An accepted client socket with an assigned player number and side.
# Post:                     Client messages are relayed during gameplay and the socket is closed.
# =================================================================================================
def handle_client(conn: socket.socket, addr: tuple[str, int], player_num: int, player_side: str) -> None:
    opponent_side = "right" if player_side == "left" else "left"
    buffer = ""

    try:
        with state_lock:
            clients[player_side] = conn
            # Second player in means the match can start.
            if len(clients) == 2:
                both_connected.set()

        # Wait until both players have connected before starting the match
        both_connected.wait()

        # Send initial configuration: START|width|height|side
        start_message = f"START|{SCREENWIDTH}|{SCREENHEIGHT}|{player_side}\n"
        conn.sendall(start_message.encode("utf-8"))

        while True:
            data = conn.recv(1024)
            if not data:
                print(f"Player {player_num} ({player_side}) disconnected. ({addr})")
                break

            buffer += data.decode("utf-8")

            # Process complete newline-delimited packets
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()
                if not line:
                    continue

                # Forward this player's game state line to the opponent
                with state_lock:
                    opponent_conn = clients.get(opponent_side)
                if opponent_conn is not None:
                    try:
                        opponent_conn.sendall((line + "\n").encode("utf-8"))
                    except OSError:
                        break

    except (ConnectionResetError, BrokenPipeError, OSError):
        print(f"Player {player_num} ({player_side}) connection lost. ({addr})")

    finally:
        with state_lock:
            clients.pop(player_side, None)
            opponent_conn = clients.get(opponent_side)
        # Notify opponent if this player disconnected mid-game
        if opponent_conn is not None:
            try:
                opponent_conn.sendall(b"DISCONNECT\n")
            except OSError:
                pass
        conn.close()


# =================================================================================================
# Author:                   Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Purpose:                  Bind the server TCP socket and host one match at a time. Each match
#                           gets two threads. When both players leave, wait for the next pair.
# Pre:                      Port 5001 is available on the host machine.
# Post:                     The listening socket is closed after Ctrl+C.
# =================================================================================================
def main() -> None:
    tcp_sock_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp_sock_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    tcp_sock_server.bind((HOST, PORT))
    tcp_sock_server.listen(2)
    print(f"Server is listening on {HOST}:{PORT}")

    try:
        while True:
            both_connected.clear()
            with state_lock:
                clients.clear()

            threads: list[threading.Thread] = []
            print("Waiting for two players...")

            for player_num in range(1, 3):
                player_side = "left" if player_num == 1 else "right"
                conn, addr = tcp_sock_server.accept()
                print(f"Player {player_num} ({player_side}) connected from {addr}")

                thread = threading.Thread(
                    target=handle_client,
                    args=(conn, addr, player_num, player_side),
                    daemon=True
                )
                threads.append(thread)
                thread.start()

            print("Both players connected. Starting game!")

            # Stay here until both player threads finish.
            for thread in threads:
                thread.join()

            print("Match over. Ready for the next pair.")

    except KeyboardInterrupt:
        print("\nServer shutting down via keyboard interrupt.")

    finally:
        tcp_sock_server.close()
        print("Server closed.")


if __name__ == "__main__":
    main()
