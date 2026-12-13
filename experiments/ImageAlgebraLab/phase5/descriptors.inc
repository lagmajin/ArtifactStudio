    // bindings 0..3 sampled, 4..5 storage, 6 constants
    constexpr auto general=VK_IMAGE_LAYOUT_GENERAL;
    struct Images { U now,prev,old,out,save; };
    Images configs[18]={
        {0,0,0,4,7},{0,0,0,5,7},{0,0,0,6,7},{4,5,6,7,8},
        {0,0,0,7,8},{0,5,6,7,4},{0,0,0,8,7},{8,0,0,7,4},{4,0,0,7,8}
    };
    for(U i=0;i<3;i++){
        U a=i+1,b=(i+2)%3+1,c=(i+1)%3+1;
        configs[9+i*3]={0,0,0,b,7};
        configs[10+i*3]={0,0,0,c,7};
        configs[11+i*3]={0,b,c,7,a};
    }
    VkDescriptorSetLayoutBinding bindings[7]{};
    for(U i=0;i<7;i++) {
        auto type=i<4?VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE:i<6?VK_DESCRIPTOR_TYPE_STORAGE_IMAGE:VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER;
        bindings[i]={i,type,1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr};
    }
    VkDescriptorSetLayoutCreateInfo lc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    lc.bindingCount=7;
    lc.pBindings=bindings;
    VkDescriptorSetLayout layout;
    VK(vkCreateDescriptorSetLayout(dev,&lc,nullptr,&layout));
    VkPipelineLayoutCreateInfo pc{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    pc.setLayoutCount=1;
    pc.pSetLayouts=&layout;
    VkPipelineLayout pl;
    VK(vkCreatePipelineLayout(dev,&pc,nullptr,&pl));
    VkDescriptorPoolSize sizes[]={{VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,72},
        {VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,36},{VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER,18}};
    VkDescriptorPoolCreateInfo poolInfo{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    poolInfo.maxSets=18;
    poolInfo.poolSizeCount=3;
    poolInfo.pPoolSizes=sizes;
    VkDescriptorPool pool;
    VK(vkCreateDescriptorPool(dev,&poolInfo,nullptr,&pool));
    VkDescriptorSet sets[18];
    for(U i=0;i<18;i++) {
        VkDescriptorSetAllocateInfo sa{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        sa.descriptorPool=pool;
        sa.descriptorSetCount=1;
        sa.pSetLayouts=&layout;
        VK(vkAllocateDescriptorSets(dev,&sa,sets+i));
        auto c=configs[i];
        U imageIndex[]={0,c.now,c.prev,c.old,c.out,c.save};
        VkDescriptorBufferInfo cb{buf,0,sizeof(params)};
        for(U j=0;j<7;j++){
            VkDescriptorImageInfo info{VK_NULL_HANDLE,view[j==6?0:imageIndex[j]],general};
            VkWriteDescriptorSet wr{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            wr.dstSet=sets[i];
            wr.dstBinding=j;
            wr.descriptorCount=1;
            wr.descriptorType=bindings[j].descriptorType;
            wr.pImageInfo=&info;
            wr.pBufferInfo=&cb;
            vkUpdateDescriptorSets(dev,1,&wr,0,nullptr);
        }
    }
