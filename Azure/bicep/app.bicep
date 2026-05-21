@description('Application name used for Azure resource names.')
param appName string = 'nba-fullstack'

@description('Deployment environment name.')
param environment string = 'prod'

@description('Azure region.')
param location string = resourceGroup().location

@description('Container Apps managed environment resource ID.')
param containerAppsEnvironmentId string

@description('ACR login server, for example myregistry.azurecr.io.')
param acrLoginServer string

@description('ACR username.')
param acrUsername string

@secure()
@description('ACR password.')
param acrPassword string

@description('Frontend image URI.')
param frontendImage string

@description('Backend image URI.')
param backendImage string

@description('MySQL hostname.')
param dbHost string

@description('MySQL port.')
param dbPort string = '3306'

@description('MySQL database name.')
param dbName string = 'nba_predictor'

@description('MySQL username.')
param dbUser string

@description('Public frontend URL used for CORS metadata. The frontend proxies /api, so this can be updated after first deploy if needed.')
param frontendUrl string = 'http://localhost'

@description('Enable TLS for external MySQL-compatible providers such as TiDB Cloud.')
param dbSsl string = 'false'

@description('Optional CA certificate path inside the backend image.')
param dbSslCa string = ''

@secure()
@description('MySQL password.')
param dbPassword string

@secure()
@description('JWT signing secret.')
param secretKey string

@description('College football data API key, if used.')
@secure()
param collegeFootballDataApiKey string = ''

var frontendAppName = '${appName}-${environment}-frontend'
var backendAppName = '${appName}-${environment}-backend'
var backendOrigin = 'http://${backendAppName}'

resource backend 'Microsoft.App/containerApps@2023-05-01' = {
  name: backendAppName
  location: location
  properties: {
    managedEnvironmentId: containerAppsEnvironmentId
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: false
        targetPort: 8000
        transport: 'auto'
      }
      registries: [
        {
          server: acrLoginServer
          username: acrUsername
          passwordSecretRef: 'acr-password'
        }
      ]
      secrets: [
        {
          name: 'acr-password'
          value: acrPassword
        }
        {
          name: 'db-password'
          value: dbPassword
        }
        {
          name: 'secret-key'
          value: secretKey
        }
        {
          name: 'college-football-data-api-key'
          value: collegeFootballDataApiKey
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'backend'
          image: backendImage
          env: [
            {
              name: 'DB_HOST'
              value: dbHost
            }
            {
              name: 'DB_PORT'
              value: dbPort
            }
            {
              name: 'DB_USER'
              value: dbUser
            }
            {
              name: 'DB_PASSWORD'
              secretRef: 'db-password'
            }
            {
              name: 'DB_NAME'
              value: dbName
            }
            {
              name: 'SECRET_KEY'
              secretRef: 'secret-key'
            }
            {
              name: 'ALGORITHM'
              value: 'HS256'
            }
            {
              name: 'ACCESS_TOKEN_EXPIRE_MINUTES'
              value: '60'
            }
            {
              name: 'ENV'
              value: 'production'
            }
            {
              name: 'FRONTEND_URL'
              value: frontendUrl
            }
            {
              name: 'DB_SSL'
              value: dbSsl
            }
            {
              name: 'DB_SSL_CA'
              value: dbSslCa
            }
            {
              name: 'COLLEGE_FOOTBALL_DATA_API_KEY'
              secretRef: 'college-football-data-api-key'
            }
          ]
          resources: {
            cpu: json('1.0')
            memory: '2Gi'
          }
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 5
        rules: [
          {
            name: 'http-scale'
            http: {
              metadata: {
                concurrentRequests: '50'
              }
            }
          }
        ]
      }
    }
  }
}

resource frontend 'Microsoft.App/containerApps@2023-05-01' = {
  name: frontendAppName
  location: location
  properties: {
    managedEnvironmentId: containerAppsEnvironmentId
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 80
        transport: 'auto'
        allowInsecure: false
      }
      registries: [
        {
          server: acrLoginServer
          username: acrUsername
          passwordSecretRef: 'acr-password'
        }
      ]
      secrets: [
        {
          name: 'acr-password'
          value: acrPassword
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'frontend'
          image: frontendImage
          env: [
            {
              name: 'BACKEND_ORIGIN'
              value: backendOrigin
            }
          ]
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 5
        rules: [
          {
            name: 'http-scale'
            http: {
              metadata: {
                concurrentRequests: '80'
              }
            }
          }
        ]
      }
    }
  }
}

output frontendUrl string = 'https://${frontend.configuration.ingress.fqdn}'
output backendInternalOrigin string = backendOrigin
