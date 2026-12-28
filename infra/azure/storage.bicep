@description('Globally unique lowercase alphanumeric storage account name.')
@minLength(3)
@maxLength(24)
param storageName string

param location string = resourceGroup().location

@description('Optional Microsoft Entra object ID for the worker managed identity.')
param workerPrincipalId string = ''

@description('Separate Gold and evidence from raw inputs for the temporary demo.')
param createDemoContainers bool = false

@description('Optional Entra object ID for the operator collecting evidence and Gold.')
param operatorPrincipalId string = ''

@allowed(['User', 'ServicePrincipal'])
param operatorPrincipalType string = 'User'

@description('Permit direct uploads by the operator for a storage-only demo.')
param operatorCanUpload bool = false

var blobContributor = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')
var blobReader = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1')
var operatorRole = operatorCanUpload ? blobContributor : blobReader

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: storageName
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    isHnsEnabled: true
    supportsHttpsTrafficOnly: true
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
  }
}

resource blobs 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
}

resource lake 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: blobs
  name: 'olist'
  properties: { publicAccess: 'None' }
}

resource demoContainers 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = [
  for name in ['olist-gold', 'olist-evidence']: if (createDemoContainers) {
    parent: blobs
    name: name
    properties: { publicAccess: 'None' }
  }
]

resource ingestRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(workerPrincipalId)) {
  name: guid(lake.id, workerPrincipalId, 'Blob Contributor')
  scope: lake
  properties: {
    principalId: workerPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: blobContributor
  }
}

resource demoWorkerRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for (name, index) in ['olist-gold', 'olist-evidence']: if (createDemoContainers && !empty(workerPrincipalId)) {
    name: guid(storage.id, name, workerPrincipalId, blobContributor)
    scope: demoContainers[index]
    properties: {
      principalId: workerPrincipalId
      principalType: 'ServicePrincipal'
      roleDefinitionId: blobContributor
    }
  }
]

resource demoOperatorRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for (name, index) in ['olist-gold', 'olist-evidence']: if (createDemoContainers && !empty(operatorPrincipalId)) {
    name: guid(storage.id, name, operatorPrincipalId, operatorRole)
    scope: demoContainers[index]
    properties: {
      principalId: operatorPrincipalId
      principalType: operatorPrincipalType
      roleDefinitionId: operatorRole
    }
  }
]

resource directLakeUpload 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (operatorCanUpload && !empty(operatorPrincipalId)) {
  scope: lake
  name: guid(lake.id, operatorPrincipalId, blobContributor)
  properties: {
    principalId: operatorPrincipalId
    principalType: operatorPrincipalType
    roleDefinitionId: blobContributor
  }
}

output dfsEndpoint string = storage.properties.primaryEndpoints.dfs
output filesystem string = lake.name
