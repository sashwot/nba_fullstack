@description('Existing Azure Container Registry name.')
param acrName string

@description('Existing Azure Container Registry login server.')
param acrLoginServer string

@description('Existing Container Apps Environment resource ID.')
param containerAppsEnvironmentId string

@description('Existing Container Apps Environment name.')
param containerAppsEnvironmentName string

output acrName string = acrName
output acrLoginServer string = acrLoginServer
output containerAppsEnvironmentId string = containerAppsEnvironmentId
output containerAppsEnvironmentName string = containerAppsEnvironmentName
