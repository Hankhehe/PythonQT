import socket
import paramiko

class MyTransport(paramiko.Transport):
    def _parse_kex_init(self, m):
        cookie = m.get_bytes(16)
        kex_algo_list = m.get_list()
        server_key_algo_list = m.get_list()
        client_encrypt_algo_list = m.get_list()
        server_encrypt_algo_list = m.get_list()
        print("Server ciphers (client->server):", client_encrypt_algo_list)
        print("Server ciphers (server->client):", server_encrypt_algo_list)
        print("Server kex:", kex_algo_list)
        print("Server host keys:", server_key_algo_list)
        super(MyTransport, self)._parse_kex_init(m)

try:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect(('192.168.10.171', 22))
    t = MyTransport(sock)
    t.start_client()
except Exception as e:
    print(f"Error: {e}")
