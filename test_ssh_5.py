import paramiko
try:
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect('192.168.10.171', username='root', password='1')
    print("Success!")
except Exception as e:
    print(f"Error: {e}")
