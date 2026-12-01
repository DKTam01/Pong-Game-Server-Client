Contact Info
============

Group Members & Email Addresses:

    McKenna (Danielle) McIntyre, mckenna.mcintyre@uky.edu
    Brenna Lambert, brenna.lambert@uky.edu
    Daniel Kee Tam, daniel.keetam@uky.edu

Versioning
==========

Github Link: https://github.com/DKTam01/Pong-Game-Server-Client

General Info
============
This file describes how to install/run your program and anything else you think the user should know

Install Instructions
====================
Run the following line to install the required libraries for this project:
`pip3 install -r requirements.txt`

How to Run
==========
From the pong folder, start the server first:
`python3 pongServer.py`

The server listens on port 5001. In two other terminals, from that same folder:
`python3 pongClient.py`

On the join screen, enter the server IP and port 5001. Use 127.0.0.1 when the
client is on the same computer as the server. The first client is the left
paddle and runs the ball. The second client is the right paddle.

Close both game windows when the match is done. The server waits for another
pair. Press Ctrl+C in the server terminal to shut it down.

Known Bugs
==========
None.

