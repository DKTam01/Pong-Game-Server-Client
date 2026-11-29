# =================================================================================================
# Contributing Authors:	    Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Email Addresses:          daniel.keetam@uky.edu, brenna.lambert@uky.edu, dmmc271@uky.edu
# Date:                     <11/29/2026>
# Purpose:                  Multithreaded TCP server that pairs two Pong clients, sends initial screen/paddle settings.
# Misc:                     Uses newline-delimited initialization messages.
# =================================================================================================

import socket
import threading
from xmlrpc import server

# Use this file to write your server logic
# You will need to support at least two clients
# You will need to keep track of where on the screen (x,y coordinates) each paddle is, the score 
# for each player and where the ball is, and relay that to each client
# I suggest you use the sync variable in pongClient.py to determine how out of sync your two
# clients are and take actions to resync the games

HOST = "0.0.0.0"
PORT = 5001
SCREENWIDTH = 640
SCREENHEIGHT = 480


# Wait for both players before starting
both_connected = threading.Event()

# =================================================================================================
# Author:                   Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Purpose:                  Handle an individual client's connection, wait for both players, send initial setup info, and log incoming messages.
# Pre:                      An accepted client socket with an assigned player number and side.
# Post:                     Incoming messages are logged and the socket is closed.
# =================================================================================================


def handle_client(conn: socket.socket, addr: tuple[str, int], player_num: int, player_side: str) -> None:
    try:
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

            print(f"Player {player_num}: {data.decode('utf-8')}")

    except (ConnectionResetError, BrokenPipeError, OSError):
        print(f"Player {player_num} ({player_side}) connection lost. ({addr})")

    finally:
        conn.close()



# =================================================================================================
# Author:                   Daniel Kee Tam, Brenna Lambert, McKenna McIntyre
# Purpose:                  Bind the server TCP socket, listen for two incoming players, spawn
#                           a worker thread for each client, and start the match once both join.
# Pre:                      Port 5001 is available on the host machine.
# Post:                     Both client threads finish and the server listening socket is closed.
# =================================================================================================
def main() -> None:
    tcp_sock_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcp_sock_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    tcp_sock_server.bind((HOST, PORT))
    tcp_sock_server.listen(2)
    print(f"Server is listening on {HOST}:{PORT}")

    threads: list[threading.Thread] = []

    try:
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
        both_connected.set()

        # Keep main thread alive until both player threads complete
        for thread in threads:
            thread.join()

    except KeyboardInterrupt:
        print("\nServer shutting down via keyboard interrupt.")

    finally:
        tcp_sock_server.close()
        print("Server closed.")


if __name__ == "__main__":
    main()
    # ----------- !!!testing!!! ----------------
    # server only closes when all players leave, ctrl-c stops new players from connecting for 
    # try:
        # connect to the host and port, then listen for incoming connections.
        # also print a message to the console to let the user know the server is listening
    #    tcp_sock_server.bind((HOST, PORT))
    #    tcp_sock_server.listen()
    #    print(f"Server is listening on {HOST}:{PORT}")

        # loop to accept incoming connections and spawn a new thread for each player
    #    while True:
    #        conn, addr = tcp_sock_server.accept()
    #        thread = threading.Thread(target=handle_client, args=(conn, addr))
    #        thread.start()

    # ctrl-c to also close the listening socket
    #except KeyboardInterrupt: 
    #    print("\nClosing the listening socket (No more players allowed).")

    # close the server socket when the server is shutting down
    #finally:
    #   print("Server is shutting down, all players have disconnected.")
    #    tcp_sock_server.close()
     # ----------- !!!testing!!! ----------------

# runs the main function when the file is executed directly
if __name__ == "__main__":
    main()
