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

class SaveCodeCommonUseLogRequest(RpcRequest):

	def __init__(self):
		RpcRequest.__init__(self, 'Promotion', '2016-12-20', 'SaveCodeCommonUseLog','hsf下线')
		self.set_method('POST')

	def get_codeId(self): # Long
		return self.get_query_params().get('codeId')

	def set_codeId(self, codeId):  # Long
		self.add_query_param('codeId', codeId)
	def get_usedScene(self): # String
		return self.get_query_params().get('usedScene')

	def set_usedScene(self, usedScene):  # String
		self.add_query_param('usedScene', usedScene)
	def get_memo(self): # String
		return self.get_query_params().get('memo')

	def set_memo(self, memo):  # String
		self.add_query_param('memo', memo)
	def get_usedAliyunId(self): # Long
		return self.get_query_params().get('usedAliyunId')

	def set_usedAliyunId(self, usedAliyunId):  # Long
		self.add_query_param('usedAliyunId', usedAliyunId)
	def get_usedTime(self): # String
		return self.get_query_params().get('usedTime')

	def set_usedTime(self, usedTime):  # String
		self.add_query_param('usedTime', usedTime)
