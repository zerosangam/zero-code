#include <stdio.h>

int main()
{
       int n;
    printf("Enter number : \n");
    scanf("%d", &n);

    if (n>18)
    {
        printf(" eligible for voting\n");
    }
    else{
         printf(" not eligible for voting\n");
    }
    

    return 0;
}
