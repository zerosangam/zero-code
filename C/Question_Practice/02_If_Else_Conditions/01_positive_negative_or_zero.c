#include <stdio.h>

int main()
{
    int num;
    printf("Enter number : \n");
    scanf("%d", &num);
if (num>0)
{
   printf(" %d is a positive number\n",num);
}else if(num==0){
    printf("This number is a %d \n",num);
}
else{
    printf("This number is a negative \n");
}

    return 0;
}