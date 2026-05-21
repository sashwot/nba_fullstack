@description('Application name used for Azure resource names.')
param appName string = 'nba-fullstack'

@description('Deployment environment name.')
param environment string = 'student'

@description('Azure region.')
param location string = resourceGroup().location

var cleanName = replace(toLower('${appName}${environment}${uniqueString(resourceGroup().id)}'), '-', '')
var acrName = take(cleanName, 50)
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

output acrName string = acr.name
output acrLoginServer string = acr.properties.loginServer
output containerAppsEnvironmentId string = containerAppsEnv.id
output containerAppsEnvironmentName string = containerAppsEnv.name
