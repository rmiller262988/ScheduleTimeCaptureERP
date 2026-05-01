using './containerapp.bicep'

param appName = 'workforce-api'
param containerEnvironmentName = 'workforce-env'
param acrName = 'workforceacr'
param imageName = 'workforce-api'
param imageTag = 'latest'
param appEnv = 'development'
param appBaseUrl = 'http://localhost:3000'
param targetPort = 8000
param cpu = '0.5'
param memory = '1Gi'
