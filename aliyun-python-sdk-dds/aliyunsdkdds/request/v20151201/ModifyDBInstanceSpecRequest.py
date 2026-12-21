# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.

from aliyunsdkcore.request import RpcRequest
from aliyunsdkdds.endpoint import endpoint_data

class ModifyDBInstanceSpecRequest(RpcRequest):

	def __init__(self):
		RpcRequest.__init__(self, 'Dds', '2015-12-01', 'ModifyDBInstanceSpec','dds')
		self.set_method('POST')

		if hasattr(self, "endpoint_map"):
			setattr(self, "endpoint_map", endpoint_data.getEndpointMap())
		if hasattr(self, "endpoint_regional"):
			setattr(self, "endpoint_regional", endpoint_data.getEndpointRegional())

	def get_ResourceOwnerId(self): # Long
		return self.get_query_params().get('ResourceOwnerId')

	def set_ResourceOwnerId(self, ResourceOwnerId):  # Long
		self.add_query_param('ResourceOwnerId', ResourceOwnerId)
	def get_DBInstanceStorage(self): # String
		return self.get_query_params().get('DBInstanceStorage')

	def set_DBInstanceStorage(self, DBInstanceStorage):  # String
		self.add_query_param('DBInstanceStorage', DBInstanceStorage)
	def get_ExtraParam(self): # String
		return self.get_query_params().get('ExtraParam')

	def set_ExtraParam(self, ExtraParam):  # String
		self.add_query_param('ExtraParam', ExtraParam)
	def get_TargetSecondaryZoneId(self): # String
		return self.get_query_params().get('TargetSecondaryZoneId')

	def set_TargetSecondaryZoneId(self, TargetSecondaryZoneId):  # String
		self.add_query_param('TargetSecondaryZoneId', TargetSecondaryZoneId)
	def get_CouponNo(self): # String
		return self.get_query_params().get('CouponNo')

	def set_CouponNo(self, CouponNo):  # String
		self.add_query_param('CouponNo', CouponNo)
	def get_TargetZoneId(self): # String
		return self.get_query_params().get('TargetZoneId')

	def set_TargetZoneId(self, TargetZoneId):  # String
		self.add_query_param('TargetZoneId', TargetZoneId)
	def get_BusinessInfo(self): # String
		return self.get_query_params().get('BusinessInfo')

	def set_BusinessInfo(self, BusinessInfo):  # String
		self.add_query_param('BusinessInfo', BusinessInfo)
	def get_SearchNodeClass(self): # String
		return self.get_query_params().get('SearchNodeClass')

	def set_SearchNodeClass(self, SearchNodeClass):  # String
		self.add_query_param('SearchNodeClass', SearchNodeClass)
	def get_DryRun(self): # Boolean
		return self.get_query_params().get('DryRun')

	def set_DryRun(self, DryRun):  # Boolean
		self.add_query_param('DryRun', DryRun)
	def get_OwnerId(self): # Long
		return self.get_query_params().get('OwnerId')

	def set_OwnerId(self, OwnerId):  # Long
		self.add_query_param('OwnerId', OwnerId)
	def get_DBInstanceClass(self): # String
		return self.get_query_params().get('DBInstanceClass')

	def set_DBInstanceClass(self, DBInstanceClass):  # String
		self.add_query_param('DBInstanceClass', DBInstanceClass)
	def get_SearchNodeCount(self): # Long
		return self.get_query_params().get('SearchNodeCount')

	def set_SearchNodeCount(self, SearchNodeCount):  # Long
		self.add_query_param('SearchNodeCount', SearchNodeCount)
	def get_TargetHiddenZoneId(self): # String
		return self.get_query_params().get('TargetHiddenZoneId')

	def set_TargetHiddenZoneId(self, TargetHiddenZoneId):  # String
		self.add_query_param('TargetHiddenZoneId', TargetHiddenZoneId)
	def get_AlignPrimaryZone(self): # Boolean
		return self.get_query_params().get('AlignPrimaryZone')

	def set_AlignPrimaryZone(self, AlignPrimaryZone):  # Boolean
		self.add_query_param('AlignPrimaryZone', AlignPrimaryZone)
	def get_OrderType(self): # String
		return self.get_query_params().get('OrderType')

	def set_OrderType(self, OrderType):  # String
		self.add_query_param('OrderType', OrderType)
	def get_ClientToken(self): # String
		return self.get_query_params().get('ClientToken')

	def set_ClientToken(self, ClientToken):  # String
		self.add_query_param('ClientToken', ClientToken)
	def get_ReadonlyReplicas(self): # String
		return self.get_query_params().get('ReadonlyReplicas')

	def set_ReadonlyReplicas(self, ReadonlyReplicas):  # String
		self.add_query_param('ReadonlyReplicas', ReadonlyReplicas)
	def get_ReplicationFactor(self): # String
		return self.get_query_params().get('ReplicationFactor')

	def set_ReplicationFactor(self, ReplicationFactor):  # String
		self.add_query_param('ReplicationFactor', ReplicationFactor)
	def get_DeleteRoleIds(self): # String
		return self.get_query_params().get('DeleteRoleIds')

	def set_DeleteRoleIds(self, DeleteRoleIds):  # String
		self.add_query_param('DeleteRoleIds', DeleteRoleIds)
	def get_EffectiveTime(self): # String
		return self.get_query_params().get('EffectiveTime')

	def set_EffectiveTime(self, EffectiveTime):  # String
		self.add_query_param('EffectiveTime', EffectiveTime)
	def get_DBInstanceId(self): # String
		return self.get_query_params().get('DBInstanceId')

	def set_DBInstanceId(self, DBInstanceId):  # String
		self.add_query_param('DBInstanceId', DBInstanceId)
	def get_AutoPay(self): # Boolean
		return self.get_query_params().get('AutoPay')

	def set_AutoPay(self, AutoPay):  # Boolean
		self.add_query_param('AutoPay', AutoPay)
	def get_ResourceOwnerAccount(self): # String
		return self.get_query_params().get('ResourceOwnerAccount')

	def set_ResourceOwnerAccount(self, ResourceOwnerAccount):  # String
		self.add_query_param('ResourceOwnerAccount', ResourceOwnerAccount)
	def get_OwnerAccount(self): # String
		return self.get_query_params().get('OwnerAccount')

	def set_OwnerAccount(self, OwnerAccount):  # String
		self.add_query_param('OwnerAccount', OwnerAccount)
	def get_SearchNodeStorage(self): # Long
		return self.get_query_params().get('SearchNodeStorage')

	def set_SearchNodeStorage(self, SearchNodeStorage):  # Long
		self.add_query_param('SearchNodeStorage', SearchNodeStorage)
	def get_TargetVswitchId(self): # String
		return self.get_query_params().get('TargetVswitchId')

	def set_TargetVswitchId(self, TargetVswitchId):  # String
		self.add_query_param('TargetVswitchId', TargetVswitchId)
