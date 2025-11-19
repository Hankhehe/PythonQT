
#region Action

def DownloadImportSample(self) -> None:
    with open('IPRange.csv',mode='w',encoding='UTF-8') as f:
        sampledata = 'ProbeID,NetWorkName,VLANID,ManageIP,GatewayIP,DNS1,DNS2,LeaseMinuteTime,DHCPStartIP,DHCPEndIP\n'\
                    +'10925416137,VLAN 999,999,192.168.99.171/24,192.168.21.254,192.168.10.201,8.8.8.8,11520,192.168.99.1,192.168.99.100\n'\
                    +'10925416137,VLAN 800,800,192.168.28.171/22,192.168.28.254,192.168.10.201,8.8.8.8,11520,192.168.28.1,192.168.28.100'
        f.write(sampledata)
    self.plainTextEdit_Result_Display.setPlainText('Conplete Download Sample')

def ImportDHCP(self) -> None:
    Datas = list()
    Errormessage = []
    try:
        option = AthenacWebAPILibry(self.lineEdit_ServerURL_ImportIPRange.text(),self.lineEdit_Account_ImportIPRange.text()
                ,base64.b64encode(self.lineEdit_Password_ImportIPRange.text().encode('UTF-8')))
        with open(self.lineEdit_FilePath_ImportIPRange.text(),newline='') as f :
                Rows = csv.reader(f)
                for Row in Rows:
                    Datas.append(Row)
        del Datas[0]
        for Data in Datas:
            RangeName = str(ipaddress.ip_interface(Data[3]).network)
            try:
                option.AddDNSByNetwork(NetworkName=Data[1],DNS1=Data[5],DNS2=Data[6],LeaseMinuteTime=int(Data[7]))
                option.AddDHCPool(RangeName=RangeName,StartIP=Data[8],EndIP=Data[9])
            except Exception as e:
                Errormessage.append(f'{Data[1]}')
        if len(Errormessage) == 0 :
            self.plainTextEdit_Result_Display.setPlainText('Conplete Import DHCP')
        else: self.plainTextEdit_Result_Display.setPlainText('DHCP Error:'+str(Errormessage))
    except Exception as e:
        self.plainTextEdit_Result_Display.setPlainText(str(e))

def ImportIPRange(self) -> None :
    Datas = list()
    Errormessage = []
    try:
        option = AthenacWebAPILibry(self.lineEdit_ServerURL_ImportIPRange.text(),self.lineEdit_Account_ImportIPRange.text()
            ,base64.b64encode(self.lineEdit_Password_ImportIPRange.text().encode('UTF-8')))
        with open(self.lineEdit_FilePath_ImportIPRange.text(),newline='') as f :
            Rows = csv.reader(f)
            for Row in Rows:
                Datas.append(Row)
        del Datas[0]
        for Data in Datas:
            try:
                option.AddNetwork(ProbeID=Data[0],NetworkName=Data[1],VLANID=Data[2])
                option.AddRange(mIP=Data[3],gwIP=Data[4],NetworkName=Data[1])
            except Exception as e:
                Errormessage.append(f'{Data[1]}')
        if len(Errormessage) == 0 :
            self.plainTextEdit_Result_Display.setPlainText('Conplete Import Range')
        else: self.plainTextEdit_Result_Display.setPlainText('Range Error:'+str(Errormessage))
    except Exception as e:
        self.plainTextEdit_Result_Display.setPlainText(str(e))
    
def GetDBConfig(self) -> None:
    result = {}
    try :
        with codecs.open(filename=self.lineEdit_ConfigPath_DBConfig_Web.text(),encoding='utf-8') as WebconfigFile:
            configdata = json5.loads(WebconfigFile.read())
            result['Web_PIXIS'] =  configdata['ConnectionStrings']['PIXIS']
            result['Web_PIXISEventLog'] =  configdata['ConnectionStrings']['PIXIS_EventLog']
    except Exception as e :
        result['Web'] = str(e)
    try :
        with codecs.open(filename=self.lineEdit_ConfigPath_DBConfig_CoreService.text(),encoding='utf-8') as CSconfigFile:
            configdata = json5.loads(CSconfigFile.read())
            result['CS_PIXIS'] =  configdata['ConnectionStrings']['PIXIS']
            result['CS_PIXISEventLog'] =  configdata['ConnectionStrings']['PIXIS_EventLog']
    except Exception as e :
        result['CS'] = str(e)
    try :
        with codecs.open(filename=self.lineEdit_ConfigPath_DBConfig_Radius.text(),encoding='utf-8') as RadiusconfigFile:
            configdata = json5.loads(RadiusconfigFile.read())
            result['Radius_PIXIS'] =  configdata['ConnectionStrings']['PIXIS']
            result['Radius_PIXISEventLog'] =  configdata['ConnectionStrings']['PIXIS_EventLog']
    except Exception as e :
        result['Radius'] = str(e)
    resultstr = ''
    for i in result:
        resultstr = resultstr + f'{i} : \n {result[i]} \n\n'
    self.plainTextEdit_Result_Display.setPlainText(resultstr)

def GetServerSSLConfig(self) -> None:
    result = {}
    try :
        with codecs.open(filename=self.lineEdit_ConfigPath_ServerSSL_Web.text(),encoding='utf-8') as WebconfigFile:
            configdata = json5.loads(WebconfigFile.read())
            result['Web_SSL'] =  configdata['SecuritySetting']['EnableSSL']
    except Exception as e :
        result['Web_SSL'] = str(e)
    try :
        with codecs.open(filename=self.lineEdit_ConfigPath_ServerSSL_CoreService.text(),encoding='utf-8') as CSconfigFile:
            configdata = json5.loads(CSconfigFile.read())
            result['CS_SSL'] =  configdata['SecuritySetting']['EnableSSL']
    except Exception as e :
        result['CS_SSL'] = str(e)
    resultstr = ''
    for i in result:
        resultstr = resultstr + f'{i} : \n {result[i]} \n\n'
    self.plainTextEdit_Result_Display.setPlainText(resultstr)

def GetProbeSSLConfig(self) -> None:
    def GetData(remotepath,localpath) -> str:
        sftp.get(remotepath,localpath)
        with codecs.open(filename='temp',encoding='big5') as f :
            data = json5.loads(f.read())
            return f"{data['SecuritySetting']['EnableSSL']}, LogExpireDay: {data['Logging']['MaxArchiveDays']}"
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(self.lineEdit_ProbeIP_ProbeSSL.text(), username=self.lineEdit_SSHAccount_ProbeSSL.text()
        , password=self.lineEdit_SSHPassword_ProbeSSL.text())
        sftp = ssh.open_sftp()
        result = f'Daemon : {GetData(remotepath="/PIXIS/Probe_Daemon/Config/ProbeDaemonSetting.cfg",localpath="temp")} \n'

        ports = self.lineEdit_Port_ProbeSSL.text().split(',')
        for port in ports:
            result = result + f'Port {port} : {GetData(remotepath=f"/PIXIS/Probe_eth{port}/Config/PortWorkerSetting.cfg",localpath="temp")} \n'
        sftp.close()
        ssh.close()
        os.remove('temp')
        self.plainTextEdit_Result_Display.setPlainText(result)
    except Exception as e:
        self.plainTextEdit_Result_Display.setPlainText(str(e))

def GetRadisIP(self) -> None:
    try:
        with codecs.open(filename=self.lineEdit_ConfigPath_DBConfig_CoreService.text(),encoding='utf-8') as f:
            config = json5.loads(f.read())
            self.plainTextEdit_Result_Display.setPlainText(f'Radis IP : {config["HAConfig"]["RedisServer"]}')
    except Exception as e:
        self.plainTextEdit_Result_Display.setPlainText(str(e))

def WriteRadisIP(self) -> None:
    data = None
    try:
        with codecs.open(filename=self.lineEdit_ConfigPath_DBConfig_CoreService.text(),encoding='utf-8') as f:
            data = json5.loads(f.read())
            data['HAConfig']['RedisServer'] = self.lineEdit_Radis_DBConfig.text()
        with codecs.open(filename=self.lineEdit_ConfigPath_DBConfig_CoreService.text(),mode='w',encoding='utf-8') as f:
            f.write(json.dumps(data,indent=4))
    except Exception as e:
        self.plainTextEdit_Result_Display.setPlainText(str(e))
    self.GetRadisIP()

def WriteDBConfig(self) -> None:
    filepaths = []
    filepaths.append(self.lineEdit_ConfigPath_DBConfig_Web.text())
    filepaths.append(self.lineEdit_ConfigPath_DBConfig_CoreService.text())
    filepaths.append(self.lineEdit_ConfigPath_DBConfig_Radius.text())
    for filepath in filepaths:
        try :
            config = None
            with codecs.open(filename=filepath,encoding='utf-8') as configfile:
                config = json5.loads(configfile.read())
            SetPIXISConnectStr = f'Data Source={self.lineEdit_SQLIP_DBConfig.text()};Initial Catalog=PIXIS;User ID={self.lineEdit_SQLAccount_DBConfig.text()};Password={self.lineEdit_SQLPWD_DBConfig.text()};MultipleActiveResultSets=True'
            SetPIXISEventConnectStr = f'Data Source={self.lineEdit_SQLIP_DBConfig.text()};Initial Catalog=PixisEventLog;User ID={self.lineEdit_SQLAccount_DBConfig.text()};Password={self.lineEdit_SQLPWD_DBConfig.text()};MultipleActiveResultSets=True'
            config['ConnectionStrings']['PIXIS'] = SetPIXISConnectStr
            config['ConnectionStrings']['PIXIS_EventLog'] = SetPIXISEventConnectStr
            with codecs.open(filename=filepath,mode='w',encoding='utf-8') as configFile:
                configFile.write(json.dumps(config,indent=4))
        except Exception :
            pass
    self.GetDBConfig()

def WriteServerSSLConfig(self) -> None:
    filepaths = []
    filepaths.append(self.lineEdit_ConfigPath_ServerSSL_Web.text())
    filepaths.append(self.lineEdit_ConfigPath_ServerSSL_CoreService.text())
    for filepath in filepaths:
        try :
            config = None
            with codecs.open(filename=filepath,encoding='utf-8') as configfile:
                config = json5.loads(configfile.read())
            config['SecuritySetting']['EnableSSL'] = bool(self.checkBox_Enabled_ServerSSL.checkState())
            with codecs.open(filename=filepath,mode='w',encoding='utf-8') as configFile:
                configFile.write(json.dumps(config,indent=4))
        except Exception :
            pass
    self.GetServerSSLConfig()

def WriteProbeSSLConfig(self) -> None:
    def WriteData(remotepath,localpath) -> None:
        sftp.get(remotepath,localpath)
        data = None
        with codecs.open(filename='temp',encoding='big5') as f :
            data = json5.loads(f.read())
            data['SecuritySetting']['EnableSSL'] = bool(self.checkBox_Enabled_ProbeSSL.checkState())
            data['Logging']['MaxArchiveDays'] = int(self.lineEdit_ExpireDay_ProbeSSL.text())
        with codecs.open(filename='temp',mode='w',encoding='big5') as f :
            f.write(json.dumps(data,indent=4))
        sftp.put(localpath, remotepath)
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(self.lineEdit_ProbeIP_ProbeSSL.text(), username=self.lineEdit_SSHAccount_ProbeSSL.text()
        , password=self.lineEdit_SSHPassword_ProbeSSL.text())
        sftp = ssh.open_sftp()
        WriteData(remotepath='/PIXIS/Probe_Daemon/Config/ProbeDaemonSetting.cfg',localpath='temp')
        ports = self.lineEdit_Port_ProbeSSL.text().split(',')
        for port in ports:
            WriteData(remotepath=f'/PIXIS/Probe_eth{port}/Config/PortWorkerSetting.cfg',localpath='temp')
        sftp.close()
        ssh.close()
        os.remove('temp')
        self.plainTextEdit_Result_Display.setPlainText('Complete')
    except Exception as e:
        self.plainTextEdit_Result_Display.setPlainText(str(e))
    
def StartAtheNACService(self) -> None:
    try :
        resultstr = ''
        servicelist = ['PIXISWebUI','PIXISCoreService','PIXISRadiusService']
        for service in  servicelist :
            if subprocess.run(['sc', 'query', service]).returncode ==1060 : 
                resultstr = resultstr + f'{service} : Service Not Found \n'
                continue
            result = subprocess.run(['sc', 'start', service]).returncode
            resultstr = resultstr + f'{service} : {result} \n'
        self.plainTextEdit_Result_Display.setPlainText(resultstr)
    except Exception as e:
        self.plainTextEdit_Result_Display.setPlainText(str(e))

def StopAtheNACService(self) -> None:
    try :
        resultstr = ''
        servicelist = ['PIXISWebUI','PIXISCoreService','PIXISRadiusService']
        for service in  servicelist :
            if subprocess.run(['sc', 'query', service]).returncode ==1060 : 
                resultstr = resultstr + f'{service} : Service Not Found \n'
                continue
            result = subprocess.run(['sc', 'stop', service]).returncode
            resultstr = resultstr + f'{service} : {result} \n'
        self.plainTextEdit_Result_Display.setPlainText(resultstr)
    except Exception as e:
        self.plainTextEdit_Result_Display.setPlainText(str(e))

def RestartProbe(self) -> None:
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(self.lineEdit_ProbeIP_ProbeSSL.text(), username=self.lineEdit_SSHAccount_ProbeSSL.text()
        , password=self.lineEdit_SSHPassword_ProbeSSL.text())
        ssh.exec_command('reboot')
        self.plainTextEdit_Result_Display.setPlainText('Finished reboot')
    except Exception as e :
        self.plainTextEdit_Result_Display.setPlainText(str(e))

#endregion Action