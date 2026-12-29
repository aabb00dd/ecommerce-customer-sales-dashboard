@description('Short lowercase run identifier used by resources and cleanup.')
@minLength(5)
@maxLength(15)
param runId string

param location string = resourceGroup().location
param operatorPrincipalId string
@allowed(['User', 'ServicePrincipal'])
param operatorPrincipalType string = 'User'
param sshPublicKey string
param vmAdminUsername string = 'olistadmin'
@allowed(['Standard_B2s', 'Standard_B2als_v2', 'Standard_B2as_v2', 'Standard_B2s_v2', 'Standard_D2as_v5', 'Standard_D2as_v4', 'Standard_D2s_v4', 'Standard_D2_v4'])
param vmSize string = 'Standard_B2s'
@allowed(['Standard_B1ms', 'Standard_B2s'])
param postgresSku string = 'Standard_B1ms'
param managedPostgres bool = true

var prefix = 'olist-${runId}'
var suffix = uniqueString(subscription().id, resourceGroup().name)
var tags = {
  project: 'olist-portfolio-demo'
  run: runId
}
var dbZoneName = '${prefix}.postgres.database.azure.com'

resource workerIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${prefix}-worker'
  location: location
  tags: tags
}

module storage 'storage.bicep' = {
  name: '${prefix}-storage'
  params: {
    storageName: 'olist${suffix}'
    location: location
    workerPrincipalId: workerIdentity.properties.principalId
    operatorPrincipalId: operatorPrincipalId
    operatorPrincipalType: operatorPrincipalType
    createDemoContainers: true
  }
}

resource workerNsg 'Microsoft.Network/networkSecurityGroups@2024-05-01' = {
  name: '${prefix}-worker'
  location: location
  tags: tags
  properties: {
    securityRules: [
      {
        name: 'DenyAllInbound'
        properties: {
          access: 'Deny'
          direction: 'Inbound'
          priority: 100
          protocol: '*'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
        }
      }
    ]
  }
}

resource network 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: '${prefix}-net'
  location: location
  tags: tags
  properties: {
    addressSpace: {
      addressPrefixes: ['10.62.0.0/16']
    }
  }
}

resource workerSubnet 'Microsoft.Network/virtualNetworks/subnets@2024-05-01' = {
  parent: network
  name: 'worker'
  properties: {
    addressPrefix: '10.62.1.0/24'
    defaultOutboundAccess: false
    networkSecurityGroup: {
      id: workerNsg.id
    }
  }
}

resource dbSubnet 'Microsoft.Network/virtualNetworks/subnets@2024-05-01' = if (managedPostgres) {
  parent: network
  name: 'postgres'
  properties: {
    addressPrefix: '10.62.2.0/27'
    delegations: [
      {
        name: 'postgres-flexible'
        properties: {
          serviceName: 'Microsoft.DBforPostgreSQL/flexibleServers'
        }
      }
    ]
  }
  // ARM serializes writes against a virtual network.
  dependsOn: [workerSubnet]
}

resource dbZone 'Microsoft.Network/privateDnsZones@2024-06-01' = if (managedPostgres) {
  name: dbZoneName
  location: 'global'
  tags: tags
}

resource dbZoneLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2024-06-01' = if (managedPostgres) {
  parent: dbZone
  name: '${prefix}-net'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: network.id
    }
  }
  dependsOn: [dbSubnet]
}

resource database 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = if (managedPostgres) {
  name: 'olist-${suffix}'
  location: location
  tags: tags
  sku: {
    name: postgresSku
    tier: 'Burstable'
  }
  properties: {
    version: '16'
    storage: {
      storageSizeGB: 32
      autoGrow: 'Disabled'
    }
    backup: {
      backupRetentionDays: 7
      geoRedundantBackup: 'Disabled'
    }
    highAvailability: {
      mode: 'Disabled'
    }
    network: {
      delegatedSubnetResourceId: dbSubnet.id
      privateDnsZoneArmResourceId: dbZone.id
      publicNetworkAccess: 'Disabled'
    }
    authConfig: {
      activeDirectoryAuth: 'Enabled'
      passwordAuth: 'Disabled'
      tenantId: tenant().tenantId
    }
  }
  dependsOn: [dbZoneLink]
}

module databaseAdmin 'postgres-admin.bicep' = if (managedPostgres) {
  name: '${prefix}-postgres-admin'
  params: {
    serverName: database.name
    identityName: workerIdentity.name
    principalId: workerIdentity.properties.principalId
  }
}

resource olistDatabase 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2024-08-01' = if (managedPostgres) {
  parent: database
  name: 'olist'
  properties: {
    charset: 'UTF8'
    collation: 'en_US.utf8'
  }
  dependsOn: [databaseAdmin]
}

resource outboundIp 'Microsoft.Network/publicIPAddresses@2024-05-01' = {
  name: '${prefix}-egress'
  location: location
  tags: tags
  sku: { name: 'Standard' }
  properties: {
    publicIPAllocationMethod: 'Static'
  }
}

resource workerNic 'Microsoft.Network/networkInterfaces@2024-05-01' = {
  name: '${prefix}-worker'
  location: location
  tags: tags
  properties: {
    ipConfigurations: [
      {
        name: 'primary'
        properties: {
          privateIPAllocationMethod: 'Dynamic'
          subnet: { id: workerSubnet.id }
          publicIPAddress: { id: outboundIp.id }
        }
      }
    ]
  }
  dependsOn: [dbZoneLink]
}

resource worker 'Microsoft.Compute/virtualMachines@2024-07-01' = {
  name: '${prefix}-worker'
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${workerIdentity.id}': {}
    }
  }
  properties: {
    hardwareProfile: {
      vmSize: vmSize
    }
    storageProfile: {
      imageReference: {
        publisher: 'Canonical'
        offer: '0001-com-ubuntu-server-jammy'
        sku: '22_04-lts-gen2'
        version: 'latest'
      }
      osDisk: {
        createOption: 'FromImage'
        diskSizeGB: 32
        managedDisk: { storageAccountType: 'StandardSSD_LRS' }
        deleteOption: 'Delete'
      }
    }
    osProfile: {
      computerName: '${prefix}-worker'
      adminUsername: vmAdminUsername
      linuxConfiguration: {
        disablePasswordAuthentication: true
        ssh: {
          publicKeys: [
            {
              path: '/home/${vmAdminUsername}/.ssh/authorized_keys'
              keyData: sshPublicKey
            }
          ]
        }
      }
    }
    networkProfile: {
      networkInterfaces: [
        {
          id: workerNic.id
          properties: { deleteOption: 'Delete' }
        }
      ]
    }
  }
}

output vmName string = worker.name
output storageName string = 'olist${suffix}'
output postgresHost string = managedPostgres ? database!.properties.fullyQualifiedDomainName : 'olist-postgres'
output postgresDatabase string = 'olist'
output workerClientId string = workerIdentity.properties.clientId
output workerLogin string = workerIdentity.name
