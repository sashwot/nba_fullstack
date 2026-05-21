@description('Application name used for Azure resource names.')
param appName string = 'nba-fullstack'

@description('Deployment environment name.')
param environment string = 'prod'

@description('Azure region.')
param location string = resourceGroup().location

@description('MySQL database name.')
param dbName string = 'nba_predictor'

@description('MySQL admin username.')
param dbAdminUser string = 'appadmin'

@secure()
@description('MySQL admin password.')
param dbAdminPassword string

var cleanName = replace(toLower('${appName}${environment}${uniqueString(resourceGroup().id)}'), '-', '')
var acrName = take(cleanName, 50)
var mysqlServerName = take('${appName}-${environment}-mysql-${uniqueString(resourceGroup().id)}', 63)
var logName = '${appName}-${environment}-logs'
var envName = '${appName}-${environment}-apps'

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: acrName
  location: location
  sku: {
    name: 'Basic'
  }
  properties: {
    adminUserEnabled: true
  }
}

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: logName
  location: location
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
  }
}

resource containerAppsEnv 'Microsoft.App/managedEnvironments@2023-05-01' = {
  name: envName
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource mysql 'Microsoft.DBforMySQL/flexibleServers@2023-12-30' = {
  name: mysqlServerName
  location: location
  sku: {
    name: 'Standard_B1ms'
    tier: 'Burstable'
  }
  properties: {
    administratorLogin: dbAdminUser
    administratorLoginPassword: dbAdminPassword
    version: '8.0.21'
    storage: {
      storageSizeGB: 20
      autoGrow: 'Enabled'
    }
    backup: {
      backupRetentionDays: 7
      geoRedundantBackup: 'Disabled'
    }
    network: {
      publicNetworkAccess: 'Enabled'
    }
    highAvailability: {
      mode: 'Disabled'
    }
  }
}

resource mysqlDatabase 'Microsoft.DBforMySQL/flexibleServers/databases@2023-12-30' = {
  name: dbName
  parent: mysql
  properties: {
    charset: 'utf8mb4'
    collation: 'utf8mb4_0900_ai_ci'
  }
}

resource allowAzureServices 'Microsoft.DBforMySQL/flexibleServers/firewallRules@2023-12-30' = {
  name: 'AllowAzureServices'
  parent: mysql
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

resource disableRequireSecureTransport 'Microsoft.DBforMySQL/flexibleServers/configurations@2023-12-30' = {
  name: 'require_secure_transport'
  parent: mysql
  properties: {
    value: 'OFF'
    source: 'user-override'
  }
}

output acrName string = acr.name
output acrLoginServer string = acr.properties.loginServer
output containerAppsEnvironmentId string = containerAppsEnv.id
output containerAppsEnvironmentName string = containerAppsEnv.name
output mysqlHost string = mysql.properties.fullyQualifiedDomainName
output dbName string = dbName
output dbAdminUser string = dbAdminUser
